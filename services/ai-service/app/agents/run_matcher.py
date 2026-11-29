from pymongo import MongoClient

from ..config import load_settings
from ..harness.run import run_agent
from .evidence import MongoDebateEvidenceReader
from .matcher import MatcherAgent
from .pool_access import MongoPoolReader

INPUT_TOPICS = ("ai.requests", "debate.round.1")


def main() -> None:
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        run_agent(MatcherAgent(MongoPoolReader(database), MongoDebateEvidenceReader(database)), list(INPUT_TOPICS),
                  deadline_s=15.0)
    finally:
        client.close()


if __name__ == "__main__":
    main()
