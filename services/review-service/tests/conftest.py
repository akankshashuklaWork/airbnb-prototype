import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json
import os
import re
from uuid import uuid4

import pytest
from app.main import Settings, create_review_app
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
        client.close()
        pytest.skip("MongoDB not reachable")
    name = "test_reviews_" + uuid4().hex
    try:
        database = client[name]
        # Read the frozen schema itself, rather than a weaker test-only validator.
        source = (Path(__file__).resolve().parents[3] / "databases/mongodb/001_init.js").read_text()
        schema = source.split("const reviews = ensure('reviews', ", 1)[1].split(");\nreviews.createIndex", 1)[0]
        schema = re.sub(r"([\w$]+)\s*:", r'"\1":', schema).replace("'", '"')
        database.create_collection(
            "reviews", validator=json.loads(schema), validationLevel="strict", validationAction="error"
        )
        yield database
    finally:
        client.drop_database(name)
        client.close()


@pytest.fixture
def api(database):
    store = MongoStore(database)
    directory = Directory()
    app = create_review_app(
        store=store,
        directory=directory,
        settings=Settings(jwt_secret="test-secret-reviews-with-at-least-32-bytes"),
        start_relay=False,
    )
    with TestClient(app) as client:
        yield client, store, directory
