from __future__ import annotations

import re
from copy import deepcopy

import pytest
from app.agents.chair_decision import consolidated_ranking
from app.domain.why_not import WhyNotError, rescore, why_not, why_not_outside_pool

TASK = {"task_id": "task-why-1", "trace_id": "trace-why-0001"}


def prop(property_id, price, rating, reviews, amenities, city="San Jose", capacity=4, kind="APARTMENT"):
    return {
        "property_id": property_id,
        "city": city,
        "property_type": kind,
        "nightly_price": price,
        "capacity": capacity,
        "rating": rating,
        "review_count": reviews,
        "amenities": amenities,
    }


def feature(property_id, rate=97.0, minutes=60, cancel=0.02, complaints=0.01):
    return {
        "property_id": property_id,
        "host_id": f"host-{property_id}",
        "host_cancel_rate": cancel,
        "host_stay_count": 30,
        "cleanliness_complaint_rate": complaints,
        "cleanliness_review_count": 30,
        "response_rate": rate,
        "response_time": minutes,
    }


def world(requirements=None):
    properties = [
        prop("p-best", 100, 4.8, 50, ["wifi", "kitchen"]),
        prop("p-close", 115, 4.7, 40, ["wifi", "kitchen"]),
        prop("p-noamen", 90, 4.9, 60, ["kitchen"]),
        prop("p-risky", 95, 4.9, 80, ["wifi", "kitchen"]),
        prop("p-small", 80, 4.9, 30, ["wifi"], capacity=1),
        prop("p-far", 70, 4.9, 30, ["wifi"], city="Fresno"),
    ]
    features = {item["property_id"]: feature(item["property_id"]) for item in properties}
    features["p-risky"] = feature("p-risky", rate=50.0)
    pool = {
        "pool_id": "pool-task-why-1",
        "task_id": TASK["task_id"],
        "trace_id": TASK["trace_id"],
        "created_at": "2027-01-01T00:00:00+00:00",
        "requirements": {
            "city": "San Jose",
            "guests": 2,
            "check_in": "2027-03-10",
            "check_out": "2027-03-13",
            "max_price_per_night": None,
            "min_rating": None,
            "required_amenities": ["wifi"],
            "property_types": [],
            **(requirements or {}),
        },
        "properties": properties,
    }
    return pool, features


def stored_rows(pool, features, recommended=None, decision_inputs=None, agents=("matcher", "risk", "value")):
    opinions = rescore(pool, features, set(agents))
    rows = [
        {"event_type": "debate.round.0.opinion", "payload": {**opinion, "task_id": TASK["task_id"]}}
        for opinion in opinions.values()
        if opinion is not None
    ]
    ranking = consolidated_ranking({name: value for name, value in opinions.items() if value})
    final = {
        "task_id": TASK["task_id"],
        "recommended_property_id": ranking[0]["property_id"] if recommended is None else recommended,
        "outcome": "CONSENSUS",
        "decision_rule_applied": "A strict majority (3 of 4 non-abstaining votes) selected the leader.",
    }
    if recommended == "":
        final["recommended_property_id"] = None
        final["outcome"] = "NO_MATCH"
        final["decision_rule_applied"] = "No candidate had sufficient documented safety evidence to pass the written rule."
    if decision_inputs is not None:
        final["decision_inputs"] = decision_inputs
    rows.append({"event_type": "ai.results.final", "payload": final})
    return rows


def rank_after(pool, features, property_id):
    opinions = rescore(pool, features, {"matcher", "risk", "value"})
    ranking = consolidated_ranking({name: value for name, value in opinions.items() if value})
    return next(index + 1 for index, row in enumerate(ranking) if row["property_id"] == property_id)


def ask(property_id, pool=None, features=None, rows=None):
    if pool is None:
        pool, features = world()
    rows = rows if rows is not None else stored_rows(pool, features)
    return why_not(TASK, pool, rows, features, property_id)


def test_recommended_property_is_reported_as_recommended():
    result = ask("p-best")
    assert result["status"] == "RECOMMENDED"
    assert result["explanation_text"] == "p-best is the recommended property."
    assert result["changes_tested"] == []


def test_factor_deltas_equal_the_stored_and_recomputed_score_gap():
    pool, features = world()
    rows = stored_rows(pool, features)
    result = why_not(TASK, pool, rows, features, "p-close")
    assert result["status"] == "OUTSCORED"
    assert result["recomputed"]["matches_stored"] is True
    stored = {row["payload"]["agent"]: row["payload"] for row in rows if row["event_type"].endswith("opinion")}
    for row in result["agent_scores"]:
        scores = {item["property_id"]: item["score"] for item in stored[row["agent"]]["ranking"]}
        assert row["this"] == scores["p-close"] and row["winner"] == scores["p-best"]
        assert row["delta"] == pytest.approx(scores["p-close"] - scores["p-best"], abs=1e-6)
        own = [item for item in result["factor_deltas"] if item["agent"] == row["agent"]]
        assert sum(item["delta"] for item in own) == pytest.approx(row["delta"], abs=1e-5)
    for item in result["factor_deltas"]:
        assert set(item) == {"agent", "factor", "this", "winner", "delta", "consolidated_delta"}
        assert item["delta"] == pytest.approx(item["this"] - item["winner"], abs=1e-6)
    total = sum(item["consolidated_delta"] for item in result["factor_deltas"])
    assert total == pytest.approx(-result["scores"]["gap"], abs=1e-5)
    assert result["rank"] == 2
    assert result["flipping_change"] == result["flipping_changes"][0]
    assert result["flipping_change"]["factor"] == "nightly_price"
    assert result["flipping_change"]["needed_change"] == "lower the nightly price from $115.00 to $97.00"
    measures = {(item["measure"], item["property_id"]): item["value"] for item in result["measured_evidence"]}
    assert measures[("combined_score", "p-close")] == result["scores"]["this"]
    assert measures[("combined_score", "p-best")] == result["scores"]["winner"]
    assert measures[("rank_after_change", "p-close")] == 1
    assert result["scores"]["agents"] == ["matcher", "risk", "value"]


def test_price_flip_is_the_smallest_whole_dollar_cut_and_really_flips():
    pool, features = world()
    result = ask("p-close", pool, features)
    price = next(item for item in result["flipping_changes"] if item["change"] == "nightly_price")
    assert price["from"] == 115.0
    assert price["step"] == 1.0
    changed = deepcopy(pool)
    next(item for item in changed["properties"] if item["property_id"] == "p-close")["nightly_price"] = price["to"]
    assert rank_after(changed, features, "p-close") == 1
    one_more = deepcopy(pool)
    next(item for item in one_more["properties"] if item["property_id"] == "p-close")["nightly_price"] = price["to"] + 1
    assert rank_after(one_more, features, "p-close") != 1
    assert "It would rank first if its nightly price were $97.00 instead of $115.00." in result["explanation_text"]


def test_missing_requested_amenity_flip_really_flips():
    pool, features = world()
    result = ask("p-noamen", pool, features)
    amenity = next(item for item in result["flipping_changes"] if item["change"] == "amenities")
    assert amenity["add"] == ["wifi"]
    changed = deepcopy(pool)
    next(item for item in changed["properties"] if item["property_id"] == "p-noamen")["amenities"].append("wifi")
    assert rank_after(changed, features, "p-noamen") == 1
    assert "it offered wifi" in result["explanation_text"]


def test_flagged_risk_signal_flip_really_flips():
    pool, features = world()
    result = ask("p-risky", pool, features)
    risk = next(item for item in result["flipping_changes"] if item["change"] == "risk_signal")
    assert risk["signal"] == "unresponsive_host"
    assert risk["from"] == {"response_rate": 50.0, "response_time": 60}
    assert risk["to"] == {"response_rate": 80.0, "response_time": 60}
    changed = deepcopy(features)
    changed["p-risky"]["response_rate"] = 80.0
    assert rank_after(pool, changed, "p-risky") == 1


def test_every_reported_flip_is_confirmed_by_an_independent_rerun():
    pool, features = world()
    for property_id in ("p-close", "p-noamen", "p-risky"):
        result = ask(property_id, pool, features)
        assert result["flipping_changes"]
        for change in result["flipping_changes"]:
            changed_pool, changed_features = deepcopy(pool), deepcopy(features)
            item = next(row for row in changed_pool["properties"] if row["property_id"] == property_id)
            if change["change"] == "nightly_price":
                item["nightly_price"] = change["to"]
            elif change["change"] == "amenities":
                item["amenities"] = sorted(set(item["amenities"]) | set(change["add"]))
            else:
                changed_features[property_id].update(change["to"])
            assert rank_after(changed_pool, changed_features, property_id) == 1
        for change in result["changes_tested"]:
            if not change["flips"]:
                assert change["new_rank"] != 1


def test_filtered_out_properties_name_the_unmet_request():
    small = ask("p-small")
    far = ask("p-far")
    assert small["status"] == "FILTERED_OUT"
    assert small["constraints"] == [{"constraint": "guests", "requested": 2, "property_value": 1}]
    assert small["explanation_text"] == "p-small was not considered because it sleeps 1 and you asked for 2 guests."
    assert far["constraints"] == [{"constraint": "city", "requested": "San Jose", "property_value": "Fresno"}]
    assert far["flipping_changes"] == [] and far["scores"] is None


def test_property_type_and_minimum_rating_filters_are_explained():
    pool, features = world({"property_types": ["HOUSE", "APARTMENT"], "min_rating": 4.75})
    for item in pool["properties"]:
        if item["property_id"] == "p-close":
            item["property_type"] = "CABIN"
    rows = stored_rows(pool, features)
    result = why_not(TASK, pool, rows, features, "p-close")
    assert result["status"] == "FILTERED_OUT"
    assert result["constraints"] == [
        {"constraint": "property_types", "requested": ["HOUSE", "APARTMENT"], "property_value": "CABIN"},
        {"constraint": "min_rating", "requested": 4.75, "property_value": 4.7},
    ]
    assert result["explanation_text"] == (
        "p-close was not considered because it is a CABIN and you asked for HOUSE, APARTMENT; "
        "it is rated 4.7 and you asked for at least 4.75."
    )


def test_unavailable_property_uses_the_recorded_availability_check():
    pool, features = world()
    inputs = {"availability_checked": True, "available_property_ids": ["p-best", "p-noamen", "p-risky"]}
    result = ask("p-close", pool, features, stored_rows(pool, features, decision_inputs=inputs))
    assert result["status"] == "NOT_AVAILABLE"
    assert result["availability"] == {"recorded": True, "checked": True, "available": False}
    assert result["explanation_text"] == "p-close was not available for your dates when the recommendation was checked."
    available = ask("p-risky", pool, features, stored_rows(pool, features, decision_inputs=inputs))
    assert available["availability"] == {"recorded": True, "checked": True, "available": True}
    assert available["status"] == "OUTSCORED"


def test_older_results_without_an_availability_record_say_so():
    result = ask("p-close")
    assert result["availability"] == {"recorded": False, "checked": None, "available": None}
    unchecked = world()
    rows = stored_rows(*unchecked, decision_inputs={"availability_checked": False, "available_property_ids": []})
    result = why_not(TASK, unchecked[0], rows, unchecked[1], "p-close")
    assert result["availability"] == {"recorded": True, "checked": False, "available": None}
    assert result["status"] == "OUTSCORED"


def test_top_scoring_property_chosen_against_by_the_rule_is_explained_without_flips():
    pool, features = world()
    result = ask("p-best", pool, features, stored_rows(pool, features, recommended="p-close"))
    assert result["status"] == "DECIDED_BY_RULE"
    assert result["flipping_changes"] == [] and result["changes_tested"] == []
    assert result["explanation_text"].startswith(
        "p-best had the highest combined score (0.956), but the final decision chose p-close:"
    )


def test_no_recommendation_reports_the_decision_rule():
    pool, features = world()
    result = ask("p-close", pool, features, stored_rows(pool, features, recommended=""))
    assert result["status"] == "NO_RECOMMENDATION"
    assert result["explanation_text"] == (
        "No property was recommended for this request. "
        "No candidate had sufficient documented safety evidence to pass the written rule."
    )


def test_changed_stored_score_is_reported_as_a_recompute_difference():
    pool, features = world()
    rows = stored_rows(pool, features)
    opinion = next(row["payload"] for row in rows if row["payload"].get("agent") == "value")
    opinion["ranking"][0]["score"] = round(opinion["ranking"][0]["score"] - 0.01, 6)
    result = why_not(TASK, pool, rows, features, "p-close")
    assert result["recomputed"]["matches_stored"] is False
    assert {item["agent"] for item in result["recomputed"]["differences"]} == {"value"}


def test_missing_risk_features_do_not_break_the_answer():
    pool, features = world()
    rows = stored_rows(pool, features)
    partial = {key: value for key, value in features.items() if key != "p-close"}
    result = why_not(TASK, pool, rows, partial, "p-close")
    assert result["status"] == "OUTSCORED"
    assert result["recomputed"]["available"] is True
    assert result["recomputed"]["matches_stored"] is False
    assert {item["agent"] for item in result["recomputed"]["differences"]} == {"risk"}
    assert result["flipping_changes"] == []
    assert result["factor_deltas"]


def test_answer_works_with_two_of_three_agents():
    pool, features = world()
    rows = stored_rows(pool, features, agents=("matcher", "value"))
    result = why_not(TASK, pool, rows, features, "p-close")
    assert result["scores"]["agents"] == ["matcher", "value"]
    assert result["recomputed"]["matches_stored"] is True
    assert all(item["change"] != "risk_signal" for item in result["changes_tested"])


def test_errors_for_unknown_property_missing_result_and_foreign_pool():
    pool, features = world()
    rows = stored_rows(pool, features)
    with pytest.raises(WhyNotError) as unknown:
        why_not(TASK, pool, rows, features, "p-nowhere")
    assert unknown.value.code == "PROPERTY_NOT_IN_POOL"
    with pytest.raises(WhyNotError) as not_ready:
        why_not(TASK, pool, [row for row in rows if row["event_type"] != "ai.results.final"], features, "p-close")
    assert not_ready.value.code == "RESULT_NOT_READY"
    with pytest.raises(WhyNotError) as foreign:
        why_not({**TASK, "trace_id": "trace-other-0001"}, pool, rows, features, "p-close")
    assert foreign.value.code == "POOL_MISMATCH"


def allowed_numbers(result):
    allowed = set()

    def walk(value):
        if isinstance(value, bool) or value is None:
            return
        if isinstance(value, int | float):
            size = abs(value)
            for text in (f"{size}", f"{size:.3f}", f"{size:,.2f}", f"{size:g}"):
                allowed.add(text)
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk({key: value for key, value in result.items() if key != "explanation_text"})
    return allowed


def test_explanations_use_only_computed_numbers_and_pool_ids():
    pool, features = world()
    pool_ids = {item["property_id"] for item in pool["properties"]}
    rows = stored_rows(pool, features)
    for property_id in sorted(pool_ids):
        result = why_not(TASK, pool, rows, features, property_id)
        text = result["explanation_text"]
        for number in re.findall(r"\d[\d,]*\.?\d*", text):
            assert number.rstrip(".") in allowed_numbers(result), (property_id, number, text)
        for mentioned in re.findall(r"\bp-[a-z]+\b", text):
            assert mentioned in pool_ids


def listing(property_id="p-outside", **changes):
    return {
        **prop(property_id, 85, 4.9, 20, ["wifi"]),
        "status": "ACTIVE",
        "created_datetime": "2026-12-01T10:00:00Z",
        **changes,
    }


def test_property_excluded_by_the_search_names_every_unmet_constraint():
    pool, features = world()
    rows = stored_rows(pool, features)
    result = why_not_outside_pool(
        TASK, pool, rows, listing(capacity=1, city="Fresno", status="INACTIVE"), available=False
    )
    assert result["status"] == "EXCLUDED_BY_SEARCH"
    assert [item["constraint"] for item in result["constraints"]] == ["status", "city", "guests", "dates"]
    assert result["constraints"][-1] == {
        "constraint": "dates", "requested": ["2027-03-10", "2027-03-13"], "property_value": "unavailable",
    }
    assert result["explanation_text"] == (
        "p-outside was not considered because it is not listed right now (its status is INACTIVE); "
        "it is in Fresno and you asked for San Jose; it sleeps 1 and you asked for 2 guests; "
        "it is not available from 2027-03-10 to 2027-03-13."
    )
    assert result["availability"] == {"recorded": False, "checked": True, "available": False}


def test_booked_dates_alone_explain_why_a_matching_listing_was_left_out():
    pool, features = world()
    result = why_not_outside_pool(TASK, pool, stored_rows(pool, features), listing(), available=False)
    assert result["status"] == "EXCLUDED_BY_SEARCH"
    assert result["explanation_text"] == (
        "p-outside was not considered because it is not available from 2027-03-10 to 2027-03-13."
    )


def test_matching_listing_outside_the_candidates_is_explained():
    pool, features = world()
    rows = stored_rows(pool, features)
    result = why_not_outside_pool(TASK, pool, rows, listing(), available=True)
    assert result["status"] == "NOT_IN_CANDIDATES"
    assert result["constraints"] == []
    assert result["explanation_text"] == (
        "p-outside matches your request but was not among the 6 candidates that were compared; "
        "the search returns at most 40 matches, highest rated first."
    )
    later = why_not_outside_pool(
        TASK, pool, rows, listing(created_datetime="2027-01-01T00:00:01Z"), available=True
    )
    assert later["listed_after_search"] is True
    assert later["explanation_text"] == (
        "p-outside matches your request but was listed after the search for this request ran."
    )
    same_second = why_not_outside_pool(
        TASK, pool, rows, listing(created_datetime="2027-01-01T00:00:00Z"), available=True
    )
    assert same_second["listed_after_search"] is False


def test_outside_pool_without_dates_skips_the_availability_check():
    pool, features = world({"check_in": None, "check_out": None})
    result = why_not_outside_pool(TASK, pool, stored_rows(pool, features), listing(), available=None)
    assert result["availability"] == {"recorded": False, "checked": False, "available": None}
    assert result["status"] == "NOT_IN_CANDIDATES"


def test_outside_pool_needs_a_result_and_the_own_pool():
    pool, features = world()
    rows = stored_rows(pool, features)
    with pytest.raises(WhyNotError) as not_ready:
        why_not_outside_pool(TASK, pool, rows[:-1], listing(), available=True)
    assert not_ready.value.code == "RESULT_NOT_READY"
    with pytest.raises(WhyNotError) as foreign:
        why_not_outside_pool({**TASK, "task_id": "task-other"}, pool, rows, listing(), available=True)
    assert foreign.value.code == "POOL_MISMATCH"


def test_outside_pool_explanations_use_only_computed_numbers():
    pool, features = world()
    rows = stored_rows(pool, features)
    requested_dates = {pool["requirements"]["check_in"], pool["requirements"]["check_out"]}
    for item, available in (
        (listing(capacity=1, city="Fresno", status="INACTIVE"), False),
        (listing(), True),
        (listing(rating=3.5), True),
    ):
        result = why_not_outside_pool(TASK, pool, rows, item, available)
        text = result["explanation_text"]
        dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", text))
        assert dates <= requested_dates
        allowed = allowed_numbers(result)
        for number in re.findall(r"\d[\d,]*\.?\d*", re.sub(r"\d{4}-\d{2}-\d{2}", "", text)):
            assert number.rstrip(".") in allowed, (number, text)


def titled_world():
    pool, features = world()
    titles = ["Garden loft", "Harbour flat", "Plain room", "Risky house", "Tiny nook", "Fresno cabin"]
    for item, title in zip(pool["properties"], titles, strict=True):
        item["title"] = title
    return pool, features


def test_the_explanation_names_listings_by_title_not_by_id():
    pool, features = titled_world()
    for property_id in ("p-best", "p-close", "p-noamen", "p-small", "p-far"):
        text = ask(property_id, pool, features)["explanation_text"]
        assert not re.search(r"\bp-[a-z]+\b", text), text
        assert "“" in text
    close = ask("p-close", pool, features)["explanation_text"]
    assert close.startswith("“Harbour flat” ranked 2 of") and "“Garden loft” scored" in close


def test_without_a_title_the_explanation_keeps_the_id():
    assert ask("p-close")["explanation_text"].startswith("p-close ranked 2 of")


def test_a_listing_outside_the_pool_is_named_by_its_own_title():
    pool, features = titled_world()
    rows = stored_rows(pool, features)
    listing = {**prop("p-new", 90, 4.5, 10, ["wifi"]), "title": "New lakeside cabin", "status": "ACTIVE"}
    text = why_not_outside_pool(TASK, pool, rows, listing, True)["explanation_text"]
    assert "p-new" not in text and "“New lakeside cabin”" in text


def test_two_listings_with_the_same_title_are_told_apart_by_price_then_by_id():
    pool, features = titled_world()
    pool["properties"][0]["title"] = pool["properties"][1]["title"] = "E2E loft"   # p-best 100, p-close 115
    text = ask("p-close", pool, features)["explanation_text"]
    assert "“E2E loft ($115.00 a night)” ranked 2 of" in text and "“E2E loft ($100.00 a night)” scored" in text
    pool["properties"][1]["nightly_price"] = 100                                     # same title and same price
    text = ask("p-close", pool, features)["explanation_text"]
    assert "“E2E loft ($100.00 a night, ...lose)”" in text and "“E2E loft ($100.00 a night, ...best)”" in text
    assert not re.search(r"\bp-[a-z]+\b", text.replace("...lose", "").replace("...best", ""))
