from __future__ import annotations

import json

import pytest
from app.agents.seed_features import SOURCE, make_features
from app.harness import benchmark_seed
from app.harness.benchmark_seed import host_of, load_pool, property_row, seed_features, seed_mysql

ITEM = {"property_id": "P-0001", "city": "San Jose", "state": "CA", "neighborhood": "Downtown",
        "property_type": "APARTMENT", "nightly_price": 48.46, "rating": 2.9, "review_count": 28, "max_guests": 1,
        "amenities": ["heating", "wifi"], "outdoor_access": True}


class Cursor:
    def __init__(self, foreign):
        self.foreign, self.calls = foreign, []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def executemany(self, sql, rows):
        self.calls.append((sql, list(rows)))

    def fetchone(self):
        return (self.foreign,)


class Connection:
    def __init__(self, foreign=0):
        self.cursor_obj, self.committed = Cursor(foreign), False

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.committed = True


class Collection:
    def __init__(self, documents=()):
        self.documents = {document["property_id"]: dict(document) for document in documents}

    def find_one(self, query, _projection=None):
        return self.documents.get(query["property_id"])

    def update_one(self, query, update, upsert=False):
        assert upsert
        self.documents[query["property_id"]] = {**self.documents.get(query["property_id"], {}), **update["$set"]}


def test_property_row_copies_every_pool_field_the_search_and_agents_read():
    row = property_row(ITEM)
    assert row["property_id"] == "P-0001" and row["host_id"] == host_of("P-0001") == "host-benchmark-P-0001"
    assert (row["city"], row["state"], row["property_type"]) == ("San Jose", "CA", "APARTMENT")
    assert (row["capacity"], row["nightly_price"], row["rating"], row["review_count"]) == (1, 48.46, 2.9, 28)
    assert row["status"] == "ACTIVE" and "Downtown" in row["title"] and "with outdoor access" in row["description"]
    assert "without outdoor access" in property_row({**ITEM, "outdoor_access": False})["description"]


def test_the_real_pool_file_loads_and_a_short_pool_is_refused(tmp_path):
    pool = load_pool()
    assert len(pool["properties"]) == 200 and pool["dataset_id"]
    short = tmp_path / "pool.json"
    short.write_text(json.dumps({**pool, "properties": pool["properties"][:199]}))
    with pytest.raises(SystemExit, match="200 unique"):
        load_pool(short)


def test_seed_mysql_refuses_a_database_with_other_properties():
    connection = Connection(foreign=3)
    with pytest.raises(SystemExit, match="3 properties outside the benchmark pool"):
        seed_mysql(connection, {"properties": [ITEM]})
    assert not connection.committed and len(connection.cursor_obj.calls) == 1


def test_seed_mysql_upserts_each_property_and_replaces_its_amenities():
    connection = Connection()
    assert seed_mysql(connection, {"properties": [ITEM]}) == 1
    sql = [call[0] for call in connection.cursor_obj.calls]
    assert any("INSERT IGNORE INTO amenities" in text for text in sql)
    assert any(text.startswith("INSERT INTO properties") and "ON DUPLICATE KEY UPDATE" in text for text in sql)
    assert sql.index(next(t for t in sql if t.startswith("DELETE FROM property_amenities"))) < len(sql) - 1
    assert connection.cursor_obj.calls[-1][1] == [("P-0001", "heating"), ("P-0001", "wifi")]
    assert connection.committed


def test_seed_features_writes_the_deterministic_synthetic_document_and_never_overwrites_real_data():
    database = {"property_features": Collection()}
    assert seed_features(database, {"properties": [ITEM]}) == 1
    stored = database["property_features"].documents["P-0001"]
    expected = make_features("P-0001", "host-benchmark-P-0001")
    assert {key: stored[key] for key in expected} == expected and stored["source"] == SOURCE
    real = {"property_features": Collection([{"property_id": "P-0001", "source": "booking-history"}])}
    with pytest.raises(SystemExit, match="not synthetic"):
        seed_features(real, {"properties": [ITEM]})


def test_the_pool_file_path_points_at_the_repository_file():
    assert benchmark_seed.POOL_FILE.exists()
