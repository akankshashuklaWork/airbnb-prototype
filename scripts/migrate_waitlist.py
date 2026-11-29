from __future__ import annotations

import os
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "databases/mysql/booking_db/V002__waitlist_offer_lifecycle.sql"
VERSION = MIGRATION.name


def _environment() -> dict[str, str]:
    values = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            name, _, value = stripped.partition("=")
            values[name.strip()] = value.strip().strip("\"'")
    values.update(os.environ)
    return values


def main() -> None:
    env = _environment()
    connection = pymysql.connect(
        host=env.get("MYSQL_HOST", "127.0.0.1"),
        port=int(env.get("MYSQL_PORT", "3307")),
        user="root",
        password=env.get("MYSQL_ROOT_PASSWORD", "dev_root_pw"),
        database="booking_db",
        autocommit=False,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(version VARCHAR(100) NOT NULL PRIMARY KEY, applied_at DATETIME(3) "
                "NOT NULL DEFAULT CURRENT_TIMESTAMP(3)) ENGINE=InnoDB"
            )
            cursor.execute("SELECT 1 FROM schema_migrations WHERE version = %s", (VERSION,))
            if cursor.fetchone():
                connection.commit()
                print(f"{VERSION} already applied")
                return
            for statement in MIGRATION.read_text(encoding="utf-8").split(";"):
                if statement.strip():
                    cursor.execute(statement)
            connection.commit()
            print(f"Applied {VERSION}")
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    main()
