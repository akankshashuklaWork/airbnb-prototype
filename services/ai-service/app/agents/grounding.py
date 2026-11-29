"""US-29 / REQ-AI-11: an explanation may say only what its evidence facts say.

`check_grounded` is the validator. It is pure (text and facts in, a list of problems out), so the explainer uses it on
its own draft, the harness uses it again on whatever an explainer publishes, and the tests run it over many explanations.

What counts as an invented fact:
  * a number (price, rating, count, percent, date part) that no evidence fact contains;
  * a property id that no evidence fact contains;
  * a property name in curly quotes that no evidence fact contains;
  * a sentence whose words mostly do not come from the facts (a claim with nothing behind it).
"""
from __future__ import annotations

import re
from typing import Any

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
PROPERTY_ID = re.compile(r"property-[0-9a-zA-Z][0-9a-zA-Z-]*")
QUOTED = re.compile(r"“([^”]+)”")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
WORD = re.compile(r"[a-z][a-z'-]+")
MIN_SHARED_WORDS = 0.6  # of a sentence's content words, at least this share must appear in the facts

# Words that carry no claim, so a sentence may use them without a matching fact.
CONNECTIVES = frozenset("""
a about after all also an and any are as at be because been before but by can could did do does for from had has have
having here how if in into is it its just may might more most much no not of on one only or other our out over own same
should so some such than that the their them then there these they this those through to too under up us very was we were
what when where which while who why will with within would you your recommend recommends recommended recommendation
because reason reasons risk risks stay stays guest guests option options choice picked pick chose chosen overall
remaining open still however finally first second third also another debate went
""".split())


def numbers(text: str) -> set[str]:
    return {normal_number(n) for n in NUMBER.findall(text)}


def normal_number(value: str) -> str:
    value = value.replace(",", "")
    if "." in value:
        value = value.rstrip("0").rstrip(".")
    return value or "0"


def normal_name(name: str) -> str:
    """Writers put a comma or full stop inside the closing quote (“IT loft,”); that is not a different name."""
    return name.strip().rstrip(",.;:!?").strip()


def facts_text(facts: list[dict[str, Any]]) -> str:
    return "\n".join(str(item.get("fact", "")) for item in facts if isinstance(item, dict))


def sentences(text: str) -> list[str]:
    """Split into sentences, but never inside a quoted property name (“St. Mark's cottage” is one name)."""
    masked = QUOTED.sub(lambda match: match.group(0).replace(".", "\x00"), text.strip())
    return [part.replace("\x00", ".").strip() for part in SENTENCE_END.split(masked) if part.strip()]


def content_words(text: str) -> set[str]:
    cleaned = PROPERTY_ID.sub(" ", QUOTED.sub(" ", text))
    return {w for w in WORD.findall(cleaned.lower()) if w not in CONNECTIVES and len(w) > 2}


def check_grounded(text: str, facts: list[dict[str, Any]]) -> list[str]:
    """Return a list of problems (empty means every number, id, quoted name and sentence is backed by the facts)."""
    problems: list[str] = []
    if not isinstance(text, str) or not text.strip():
        return ["the explanation is empty"]
    if not isinstance(facts, list) or not facts:
        return ["there are no evidence facts"]
    allowed_text = facts_text(facts)
    allowed_numbers = numbers(allowed_text)
    allowed_ids = set(PROPERTY_ID.findall(allowed_text))
    allowed_names = {normal_name(n) for n in QUOTED.findall(allowed_text)}
    allowed_words = content_words(allowed_text)
    for number in sorted(numbers(text) - allowed_numbers):
        problems.append(f"the number {number} is not in any evidence fact")
    for property_id in sorted(set(PROPERTY_ID.findall(text)) - allowed_ids):
        problems.append(f"the property id {property_id} is not in any evidence fact")
    for name in sorted({normal_name(n) for n in QUOTED.findall(text)} - allowed_names):
        problems.append(f"the property name “{name}” is not in any evidence fact")
    for sentence in sentences(text):
        words = content_words(sentence)
        if not words:
            continue
        shared = len(words & allowed_words) / len(words)
        if shared < MIN_SHARED_WORDS:
            problems.append(f"this sentence is not backed by the facts: {sentence[:80]}")
    return problems


def check_facts(facts: Any) -> list[str]:
    """The shape of evidence_facts: a non-empty list of {fact, source_ref}, both non-blank text."""
    if not isinstance(facts, list) or not facts:
        return ["evidence_facts must be a non-empty list"]
    problems = []
    for index, item in enumerate(facts):
        if not isinstance(item, dict):
            problems.append(f"evidence fact {index} is not an object")
            continue
        for key in ("fact", "source_ref"):
            value = item.get(key)
            if not isinstance(value, str) or not value.strip():
                problems.append(f"evidence fact {index} has no {key}")
    return problems
