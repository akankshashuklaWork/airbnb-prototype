from __future__ import annotations

from app.agents.grounding import check_facts, check_grounded

FACTS = [
    {"fact": "The recommended stay is “Garden loft” in San Jose.", "source_ref": "pool:p/property-1"},
    {"fact": "It costs $120 per night.", "source_ref": "pool:p/property-1/nightly_price"},
    {"fact": "It is rated 4.8 out of 5 from 31 reviews.", "source_ref": "pool:p/property-1/rating"},
    {"fact": "Flagged on missing requested amenities: kitchen, wifi.", "source_ref": "message:risk"},
]


def test_text_made_of_the_facts_is_grounded():
    text = ("The recommended stay is “Garden loft” in San Jose. It costs $120 per night. "
            "It is rated 4.8 out of 5 from 31 reviews. Flagged on missing requested amenities: kitchen, wifi.")
    assert check_grounded(text, FACTS) == []


def test_plain_connecting_words_do_not_need_a_fact():
    text = ("We recommend “Garden loft” in San Jose because it costs $120 per night. "
            "The remaining risk is the missing kitchen and wifi.")
    assert check_grounded(text, FACTS) == []


def test_an_invented_number_is_reported():
    problems = check_grounded("“Garden loft” costs $95 per night.", FACTS)
    assert any("number 95" in p for p in problems)


def test_the_same_number_written_differently_is_still_the_same_number():
    assert check_grounded("“Garden loft” costs $120.00 per night.", FACTS) == []
    assert check_grounded("It is rated 4.80 out of 5.", FACTS) == []


def test_an_invented_property_id_or_name_is_reported():
    assert any("property-999" in p for p in check_grounded("Also look at property-999 in San Jose.", FACTS))
    assert any("Sea view" in p for p in check_grounded("Also look at “Sea view” in San Jose.", FACTS))


def test_a_sentence_with_nothing_behind_it_is_reported():
    problems = check_grounded("“Garden loft” in San Jose costs $120 per night. The neighbourhood has excellent restaurants "
                              "and a quiet beach nearby.", FACTS)
    assert any("not backed by the facts" in p and "restaurants" in p for p in problems)


def test_empty_text_or_no_facts_is_refused():
    assert check_grounded("   ", FACTS)
    assert check_grounded("It costs $120 per night.", [])


def test_the_shape_of_evidence_facts():
    assert check_facts(FACTS) == []
    assert check_facts([]) and check_facts("x")
    assert check_facts([{"fact": "x"}])  # no source_ref
    assert check_facts([{"fact": " ", "source_ref": "a"}])
    assert check_facts(["x"])


def test_a_comma_or_full_stop_inside_the_closing_quote_is_not_a_different_name():
    assert check_grounded("The runner-up was “Garden loft,” at $120 per night.", FACTS) == []
    assert check_grounded("Try “Garden loft.” It costs $120 per night.", FACTS) == []
