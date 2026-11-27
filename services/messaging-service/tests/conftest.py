import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import os
from uuid import uuid4

import pytest
from app.main import Settings, create_messaging_app
from app.store import MongoStore
from fastapi.testclient import TestClient
from helpers import Directory
from pymongo import MongoClient


@pytest.fixture
def database():
    client = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=1500, tz_aware=True)
    try:
        client.admin.command("ping")
    except Exception:
        pytest.skip("MongoDB not reachable")
    name = "test_messaging_" + uuid4().hex
    try:
        yield client[name]
    finally:
        client.drop_database(name)
        client.close()


@pytest.fixture
def api(database):
    store = MongoStore(database)
    store.ensure_indexes()
    app = create_messaging_app(
        store=store,
        directory=Directory(),
        settings=Settings(jwt_secret="test-secret-messaging-with-at-least-32-bytes"),
        start_relay=False,
    )
    with TestClient(app) as client:
        yield client, store
