"""One-time migration for pre-messaging databases. Stop messaging writers before running."""

from pymongo import MongoClient

from .store import LEGACY_INDEX, MongoStore, ensure_thread_pair_index


def migrate(database):
    threads = database.threads
    updates = []
    for row in threads.find():
        participants = row.get("participants", [])
        guest = [p["user_id"] for p in participants if p.get("role") == "guest"]
        host = [p["user_id"] for p in participants if p.get("role") == "host"]
        if len(participants) != 2 or len(guest) != 1 or len(host) != 1:
            raise RuntimeError("Thread migration needs one guest and one host in every existing thread")
        updates.append((row["_id"], {"guest_id": guest[0], "host_id": host[0]}))
    for identifier, fields in updates:
        threads.update_one({"_id": identifier}, {"$set": fields})
    ensure_thread_pair_index(threads)
    if LEGACY_INDEX in threads.index_information():
        threads.drop_index(LEGACY_INDEX)
    MongoStore(database).ensure_indexes()


if __name__ == "__main__":
    from .main import Settings

    settings = Settings.from_env()
    with MongoClient(settings.mongo_url, serverSelectionTimeoutMS=2000) as client:
        migrate(client[settings.mongo_db])
    print("Messaging indexes ready; existing conversations retained")
