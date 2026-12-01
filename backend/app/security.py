import hmac
import secrets

from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, URLSafeTimedSerializer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from .config import settings
from .database import db_session
from .models import User

pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
SESSION_COOKIE = "apply_maxx_session"
CSRF_COOKIE = "apply_maxx_csrf"
CSRF_HEADER = "x-csrf-token"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_EXEMPT_PATHS = {"/api/v1/auth/sign-in", "/api/v1/auth/sign-up", "/api/v1/auth/sign-out"}


def hash_password(password: str) -> str:
    return pwd.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return pwd.verify(password, hashed)


def serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings().auth_secret, salt="apply-maxx-session")


def issue_session(user_id: str) -> str:
    return serializer().dumps({"sub": user_id})


def issue_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def verify_csrf(request: Request) -> None:
    if request.method not in UNSAFE_METHODS:
        return
    if request.url.path in CSRF_EXEMPT_PATHS:
        return
    if SESSION_COOKIE not in request.cookies:
        return

    origin = request.headers.get("origin")
    should_enforce = bool(origin) or settings().csrf_enforce_all or settings().is_production
    if not should_enforce:
        return

    if origin and origin.rstrip("/") != settings().normalized_app_url:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF origin mismatch")

    cookie_token = request.cookies.get(CSRF_COOKIE)
    header_token = request.headers.get(CSRF_HEADER)
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid or missing CSRF token")


def current_user(request: Request, db: Session = Depends(db_session)) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required")
    try:
        user_id = serializer().loads(token, max_age=60 * 60 * 24 * 7)["sub"]
    except (BadSignature, KeyError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid session")
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown session")
    return user
