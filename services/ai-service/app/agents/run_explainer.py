from __future__ import annotations

from pymongo import MongoClient

from ..config import load_settings
from ..harness.run import run_agent
from .evidence import MongoDebateEvidenceReader
from .explainer import ExplainerAgent, OllamaExplanationWriter
from .pool_access import MongoPoolReader


def main() -> None:
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        # The local model is optional: when it is down or its text is not grounded, the template text is published.
        writer = OllamaExplanationWriter(settings.ollama_url, settings.ollama_model, timeout=settings.explainer_timeout_s)
        run_agent(ExplainerAgent(MongoPoolReader(database), MongoDebateEvidenceReader(database), writer),
                  ["ai.results"], deadline_s=30.0)
    finally:
        client.close()


if __name__ == "__main__":
    main()
