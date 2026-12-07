from __future__ import annotations

from pymongo import MongoClient

from ..config import load_settings
from ..harness.run import run_agent
from .parser import HttpPropertySearch, MongoPoolStore, ParserAgent
from .requirements import OllamaParser
from .semantic_cache import CachedParser, MongoCacheStore, OllamaEmbedder


def build_llm(settings, database):
    llm = OllamaParser(settings.ollama_url, settings.ollama_model, timeout=settings.parser_timeout_s)
    if not settings.semantic_cache:
        return llm
    store = MongoCacheStore(database)
    store.ensure_indexes()
    embedder = OllamaEmbedder(settings.ollama_url, settings.embed_model)
    return CachedParser(llm, embedder, store, threshold=settings.semantic_threshold, miss_mode=settings.semantic_miss)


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
            build_llm(settings, database),
        )
        run_agent(agent, ["ai.requests"], deadline_s=settings.parser_deadline_s)
    finally:
        client.close()


if __name__ == "__main__":
    main()
