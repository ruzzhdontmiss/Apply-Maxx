import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_apply_maxx.db")
os.environ.setdefault("AUTH_SECRET", "test-secret")

from pydantic_settings import SettingsConfigDict

from backend.app.config import Settings, settings
from backend.app.rate_limit import limiter

# Ensure unit tests are isolated from developer .env files
Settings.model_config = SettingsConfigDict(env_file=None, extra="ignore")
settings.cache_clear()
limiter._redis_client = None
