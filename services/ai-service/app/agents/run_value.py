from pymongo import MongoClient

from ..config import load_settings
from ..harness.run import run_agent
from ..store.learning import MongoLearningStore
from .evidence import MongoDebateEvidenceReader
from .pool_access import MongoPoolReader
from .value import DEFAULT_VERSION, WEIGHTS, ValueAgent
from .versions import ensure_default_version, version_reader

INPUT_TOPICS = ("ai.requests", "debate.round.1")


def main() -> None:
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        MongoLearningStore(database).ensure_indexes()
        ensure_default_version(database, ValueAgent.name, DEFAULT_VERSION, WEIGHTS)
        versions = version_reader(database, ValueAgent.name, WEIGHTS)
        agent = ValueAgent(MongoPoolReader(database), MongoDebateEvidenceReader(database), versions)
        run_agent(agent, list(INPUT_TOPICS), deadline_s=15.0)
    finally:
        client.close()


if __name__ == "__main__":
    main()
