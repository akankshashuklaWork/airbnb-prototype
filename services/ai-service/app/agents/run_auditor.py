from pymongo import MongoClient

from ..config import load_settings
from ..harness.run import run_agent
from .auditor import AuditorAgent
from .evidence import MongoDebateEvidenceReader


def main() -> None:
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        run_agent(AuditorAgent(MongoDebateEvidenceReader(database)), ["debate.round.1"], deadline_s=10.0)
    finally:
        client.close()


if __name__ == "__main__":
    main()
