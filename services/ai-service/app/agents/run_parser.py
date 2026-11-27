from __future__ import annotations

from pymongo import MongoClient

from ..config import load_settings
from ..harness.run import run_agent
from .parser import HttpPropertySearch, MongoPoolStore, ParserAgent
from .requirements import OllamaParser


def main() -> None:
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        pools = MongoPoolStore(database)
        pools.ensure_indexes()
        agent = ParserAgent(
            HttpPropertySearch(settings.property_service_url, timeout=settings.parser_timeout_s),
            pools,
            OllamaParser(settings.ollama_url, settings.ollama_model, timeout=settings.parser_timeout_s),
        )
        run_agent(agent, ["ai.requests"], deadline_s=20.0)
    finally:
        client.close()


if __name__ == "__main__":
    main()
