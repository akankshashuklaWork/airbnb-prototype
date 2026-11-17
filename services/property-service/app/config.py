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


def load_settings() -> Settings:
    env = os.environ
    return Settings(
        jwt_secret=env.get("JWT_SECRET", Settings.jwt_secret),
        mysql_host=env.get("MYSQL_HOST", Settings.mysql_host),
        mysql_port=int(env.get("MYSQL_PORT", Settings.mysql_port)),
        mysql_password=env.get("PROPERTY_DB_PASSWORD", Settings.mysql_password),
    )
