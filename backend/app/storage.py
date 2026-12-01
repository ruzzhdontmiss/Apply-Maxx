import logging
from datetime import timedelta

import boto3
from botocore.exceptions import ClientError

from .config import settings

logger = logging.getLogger("apply_maxx.storage")


def s3_client():
    config = settings()
    if not all([config.storage_endpoint, config.storage_access_key, config.storage_secret_key]):
        raise RuntimeError("S3-compatible storage is not configured")
    return boto3.client(
        "s3",
        endpoint_url=config.storage_endpoint,
        aws_access_key_id=config.storage_access_key,
        aws_secret_access_key=config.storage_secret_key,
        region_name=config.storage_region,
    )


def ensure_bucket(cors_origin: str | None = None) -> bool:
    """Create the private bucket if missing and apply restrictive CORS for direct uploads."""
    config = settings()
    try:
        client = s3_client()
    except RuntimeError:
        return False

    bucket = config.storage_bucket
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"404", "NoSuchBucket", "NotFound"}:
            client.create_bucket(Bucket=bucket)
            logger.info("Created private storage bucket %s", bucket)
        else:
            raise

    origin = cors_origin or config.app_url
    try:
        client.put_bucket_cors(
            Bucket=bucket,
            CORSConfiguration={
                "CORSRules": [
                    {
                        "AllowedOrigins": [origin],
                        "AllowedMethods": ["PUT", "GET", "HEAD"],
                        "AllowedHeaders": ["Content-Type", "Authorization"],
                        "ExposeHeaders": ["ETag"],
                        "MaxAgeSeconds": 300,
                    }
                ]
            },
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "NotImplemented":
            logger.info("Storage backend does not implement PutBucketCors; configure CORS on server")
        else:
            raise
    return True


def signed_upload(key: str, content_type: str) -> str:
    return s3_client().generate_presigned_url(
        "put_object",
        Params={"Bucket": settings().storage_bucket, "Key": key, "ContentType": content_type},
        ExpiresIn=int(timedelta(minutes=10).total_seconds()),
    )


def signed_download(key: str) -> str:
    return s3_client().generate_presigned_url(
        "get_object",
        Params={"Bucket": settings().storage_bucket, "Key": key},
        ExpiresIn=int(timedelta(minutes=5).total_seconds()),
    )


def private_bytes(key: str) -> bytes:
    return s3_client().get_object(Bucket=settings().storage_bucket, Key=key)["Body"].read()


def put_private_bytes(key: str, data: bytes, content_type: str = "application/pdf") -> None:
    s3_client().put_object(
        Bucket=settings().storage_bucket,
        Key=key,
        Body=data,
        ContentType=content_type,
    )
