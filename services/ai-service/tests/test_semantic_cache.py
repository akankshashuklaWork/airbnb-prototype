from __future__ import annotations

import pytest
from app.agents.requirements import ParserUnavailable, Requirements
from app.agents.semantic_cache import (
    CachedParser,
    EmbeddingUnavailable,
    MemoryCacheStore,
    cosine,
    fingerprint,
)

# Two wordings of one request share a direction; a different request points elsewhere.
VECTORS = {
    "Find a cheap apartment in San Jose for 2 guests": [1.0, 0.0, 0.0],
    "Find an affordable apartment in San Jose for two guests": [0.98, 0.1, 0.0],
    "Find a luxury villa in Rome for 6 guests": [0.0, 1.0, 0.0],
    "Find a cheap apartment in Seattle for 2 guests": [0.99, 0.05, 0.0],  # same wording shape, different city
}


class FakeEmbedder:
    def __init__(self):
        self.down = False

    def embed(self, text):
        if self.down:
            raise EmbeddingUnavailable("down")
        return VECTORS[text]


class FakeLLM:
    model = "fake-model"

    def __init__(self):
        self.calls = 0
        self.fail = False

    def parse(self, text):
        self.calls += 1
        if self.fail:
            raise ParserUnavailable("down")
        return Requirements(city="San Jose" if "San Jose" in text else "Other", guests=2)


def make(**kw):
    llm, embedder, store = FakeLLM(), FakeEmbedder(), MemoryCacheStore()
    return CachedParser(llm, embedder, store, **kw), llm, embedder, store


def test_same_meaning_and_same_facts_reuses_the_model_answer():
    cache, llm, _, _ = make()
    first = cache.parse("Find a cheap apartment in San Jose for 2 guests")
    second = cache.parse("Find an affordable apartment in San Jose for two guests")
    assert llm.calls == 1
    assert second == first
    assert (cache.stats.hits, cache.stats.misses) == (1, 1)
    assert cache.stats.hit_ratio == 0.5


def test_different_meaning_is_a_miss():
    cache, llm, _, _ = make()
    cache.parse("Find a cheap apartment in San Jose for 2 guests")
    cache.parse("Find a luxury villa in Rome for 6 guests")
    assert llm.calls == 2 and cache.stats.hits == 0


def test_similar_wording_with_a_different_city_never_hits():
    cache, llm, _, _ = make()
    cache.parse("Find a cheap apartment in San Jose for 2 guests")
    cache.parse("Find a cheap apartment in Seattle for 2 guests")  # vectors are 0.99 alike, facts differ
    assert llm.calls == 2 and cache.stats.hits == 0


def test_a_higher_threshold_turns_a_near_match_into_a_miss():
    cache, llm, _, _ = make(threshold=0.999)
    cache.parse("Find a cheap apartment in San Jose for 2 guests")
    cache.parse("Find an affordable apartment in San Jose for two guests")
    assert llm.calls == 2


def test_embedder_failure_runs_the_model_and_counts_an_error():
    cache, llm, embedder, store = make()
    embedder.down = True
    assert cache.parse("Find a cheap apartment in San Jose for 2 guests").city == "San Jose"
    assert llm.calls == 1 and cache.stats.errors == 1 and store.entries == []


def test_model_failure_still_raises_and_stores_nothing():
    cache, llm, _, store = make()
    llm.fail = True
    with pytest.raises(ParserUnavailable):
        cache.parse("Find a cheap apartment in San Jose for 2 guests")
    assert store.entries == []


def test_a_different_model_does_not_share_entries():
    cache, llm, _, store = make()
    cache.parse("Find a cheap apartment in San Jose for 2 guests")
    llm.model = "other-model"
    cache.parse("Find an affordable apartment in San Jose for two guests")
    assert llm.calls == 2 and len(store.entries) == 2


def test_cosine_and_fingerprint_basics():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == 0.0
    assert cosine([1], [1, 2]) == 0.0
    assert fingerprint("Find a house in Austin for 3 guests") == fingerprint("find a HOUSE in austin for three guests")
    assert fingerprint("Find a house in Austin for 3 guests") != fingerprint("Find a house in Austin for 4 guests")


def test_settings_switch_defaults_off_and_reads_env(monkeypatch):
    from app.config import load_settings
    monkeypatch.delenv("SEMANTIC_CACHE", raising=False)
    assert load_settings().semantic_cache is False
    monkeypatch.setenv("SEMANTIC_CACHE", "1")
    monkeypatch.setenv("SEMANTIC_THRESHOLD", "0.9")
    s = load_settings()
    assert s.semantic_cache is True and s.semantic_threshold == 0.9


def test_build_llm_wraps_only_when_switched_on():
    from app.agents.requirements import OllamaParser
    from app.agents.run_parser import build_llm
    from app.config import Settings

    class Db:
        def __getitem__(self, name):
            return self

        def create_index(self, *a, **k):
            pass

    assert isinstance(build_llm(Settings(), Db()), OllamaParser)
    assert isinstance(build_llm(Settings(semantic_cache=True), Db()), CachedParser)


def test_parser_deadline_keeps_its_default_and_can_be_raised(monkeypatch):
    from app.config import load_settings
    monkeypatch.delenv("PARSER_DEADLINE_S", raising=False)
    assert load_settings().parser_deadline_s == 20.0
    monkeypatch.setenv("PARSER_DEADLINE_S", "200")
    assert load_settings().parser_deadline_s == 200.0
