import logging
import time
from collections import defaultdict, deque

import redis
from fastapi import HTTPException, Request, status

from .config import settings

logger = logging.getLogger("apply_maxx.rate_limit")


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._redis_client: redis.Redis | None = None

    def reset(self) -> None:
        self._hits.clear()

    def _get_redis(self) -> redis.Redis | None:
        url = settings().redis_url
        if not url:
            return None
        if self._redis_client is None:
            self._redis_client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1.0)
        return self._redis_client

    def _check_redis(self, client: redis.Redis, key: str, limit: int, window_seconds: int) -> bool:
        try:
            now_bucket = int(time.time() // window_seconds)
            redis_key = f"rl:{key}:{now_bucket}"
            pipe = client.pipeline()
            pipe.incr(redis_key)
            pipe.expire(redis_key, window_seconds + 2)
            count, _ = pipe.execute()
            return int(count) <= limit
        except redis.RedisError as exc:
            logger.warning("Redis rate limiter unavailable, using local fallback: %s", type(exc).__name__)
            return True

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        if not settings().rate_limit_enabled or limit <= 0:
            return
        client = self._get_redis()
        if client is not None:
            allowed = self._check_redis(client, key, limit, window_seconds)
            if not allowed:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please slow down.",
                    headers={"Retry-After": str(window_seconds)},
                )
            return

        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please slow down.",
                headers={"Retry-After": str(window_seconds)},
            )
        bucket.append(now)


limiter = SlidingWindowLimiter()


def enforce_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    is_auth = request.url.path.startswith("/api/v1/auth/")
    limit = settings().rate_limit_auth_per_min if is_auth else settings().rate_limit_api_per_min
    bucket_name = f"{'auth' if is_auth else 'api'}:{client_ip}"
    limiter.check(bucket_name, limit=limit, window_seconds=60)
