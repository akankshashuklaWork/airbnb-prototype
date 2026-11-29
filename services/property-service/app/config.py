"""Settings read from environment variables (see .env.example). Nothing secret is hard-coded except a dev-only default."""
from __future__ import annotations

import os
from dataclasses import dataclass

PROPERTY_DB_NAME = "property_db"


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"  # must equal user-service's JWT_SECRET so its tokens verify here
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3307
    mysql_user: str = "property_svc"
    mysql_password: str = "dev_property_pw"
    redis_url: str = "redis://127.0.0.1:6380/0"  # compose maps Redis to 6380; set REDIS_URL="" to run without a cache
    redis_timeout: float = 0.05  # 50 ms per call (ADR-006): a slow Redis must not slow search down
    search_cache_ttl: int = 60
    # Benchmark only (US-16, R-9.5 control): search ignores the three listing indexes. Never set it in a real deployment.
    search_ignore_indexes: bool = False


def load_settings() -> Settings:
    env = os.environ
    return Settings(
        jwt_secret=env.get("JWT_SECRET", Settings.jwt_secret),
        mysql_host=env.get("MYSQL_HOST", Settings.mysql_host),
        mysql_port=int(env.get("MYSQL_PORT", Settings.mysql_port)),
        mysql_password=env.get("PROPERTY_DB_PASSWORD", Settings.mysql_password),
        redis_url=env.get("REDIS_URL", Settings.redis_url),
        redis_timeout=float(env.get("REDIS_TIMEOUT_SECONDS", Settings.redis_timeout)),
        search_cache_ttl=int(env.get("SEARCH_CACHE_TTL_SECONDS", Settings.search_cache_ttl)),
        search_ignore_indexes=env.get("SEARCH_IGNORE_INDEXES", "").lower() in ("1", "true", "yes"),
    )
