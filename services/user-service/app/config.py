"""Settings read from environment variables (see .env.example). Nothing secret is hard-coded except a dev-only default."""
from __future__ import annotations

import os
from dataclasses import dataclass

USER_DB_NAME = "user_db"


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"  # dev placeholder; real value comes from JWT_SECRET (ADR-011 limitation)
    jwt_ttl_seconds: int = 3600  # tokens live 60 minutes (docs/api-specification.md 1)
    bcrypt_rounds: int = 12
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3307
    mysql_user: str = "user_svc"
    mysql_password: str = "dev_user_pw"


def load_settings() -> Settings:
    env = os.environ
    return Settings(
        jwt_secret=env.get("JWT_SECRET", Settings.jwt_secret),
        mysql_host=env.get("MYSQL_HOST", Settings.mysql_host),
        mysql_port=int(env.get("MYSQL_PORT", Settings.mysql_port)),
        mysql_password=env.get("USER_DB_PASSWORD", Settings.mysql_password),
    )
