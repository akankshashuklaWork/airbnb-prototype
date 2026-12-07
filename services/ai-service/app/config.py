from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"
    kafka_bootstrap: str = "127.0.0.1:9092"
    mongo_url: str = "mongodb://127.0.0.1:27017"
    mongo_db: str = "rental_mongo"
    mongo_timeout_ms: int = 2000
    ws_poll_seconds: float = 0.5
    ws_ping_seconds: float = 20.0
    task_timeout_s: float = 60.0
    fault_injection: bool = False
    property_service_url: str = "http://127.0.0.1:8002"
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:8b"
    parser_timeout_s: float = 8.0
    parser_deadline_s: float = 20.0
    explainer_timeout_s: float = 20.0
    ai_reviewer_token: str | None = None
    semantic_cache: bool = False  # SEMANTIC_CACHE=1 reuses the parser model answer for repeated or reworded requests
    embed_model: str = "nomic-embed-text"
    semantic_threshold: float = 0.85
    semantic_miss: str = "wait"  # SEMANTIC_MISS=rules: rules at once on a miss, model fills the cache later


def load_settings() -> Settings:
    d = Settings()
    return Settings(
        jwt_secret=os.getenv("JWT_SECRET", d.jwt_secret),
        kafka_bootstrap=os.getenv("KAFKA_BOOTSTRAP", d.kafka_bootstrap),
        mongo_url=os.getenv("MONGO_URL", d.mongo_url),
        mongo_db=os.getenv("MONGO_DB", d.mongo_db),
        fault_injection=os.getenv("AI_FAULT_INJECTION") == "1",
        task_timeout_s=float(os.getenv("TASK_TIMEOUT_S", d.task_timeout_s)),
        property_service_url=os.getenv("PROPERTY_SERVICE_URL", d.property_service_url),
        ollama_url=os.getenv("OLLAMA_URL", d.ollama_url),
        ollama_model=os.getenv("OLLAMA_MODEL", d.ollama_model),
        parser_timeout_s=float(os.getenv("PARSER_TIMEOUT_S", d.parser_timeout_s)),
        parser_deadline_s=float(os.getenv("PARSER_DEADLINE_S", d.parser_deadline_s)),
        explainer_timeout_s=float(os.getenv("EXPLAINER_TIMEOUT_S", d.explainer_timeout_s)),
        ai_reviewer_token=os.getenv("AI_REVIEWER_TOKEN"),
        semantic_cache=os.getenv("SEMANTIC_CACHE") == "1",
        embed_model=os.getenv("EMBED_MODEL", d.embed_model),
        semantic_threshold=float(os.getenv("SEMANTIC_THRESHOLD", d.semantic_threshold)),
        semantic_miss=os.getenv("SEMANTIC_MISS", d.semantic_miss),
    )
