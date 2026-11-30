from pymongo import MongoClient

from ..config import load_settings
from ..harness.run import run_agent
from .evidence import MongoDebateEvidenceReader
from .reflection import reflection_enabled
from .risk import RiskAgent
from .risk_access import MongoRiskDataReader

INPUT_TOPICS = ("ai.requests", "debate.round.1")


def main() -> None:
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        agent = RiskAgent(MongoRiskDataReader(database), MongoDebateEvidenceReader(database), reflection_enabled())
        run_agent(agent, list(INPUT_TOPICS), deadline_s=15.0)
    finally:
        client.close()


if __name__ == "__main__":
    main()
