# Live change request: what to touch (R-13.12)

During the demo the instructor may ask for a small requirement change. For each likely request this page lists the service and contract that are affected, what has to change, the cache, database and dashboard effects, and the command that proves it. Every file path below was read in the code on 2026-11-30; a line marked **check** was not traced and must be confirmed while doing the change.

Rule of thumb for what to say out loud first: *which service owns the rule, which Kafka event or API contract carries it, and what else reads it.*

## 1. Add a pet-friendly filter

Today `pet_friendly` does not exist: it is left out of the amenity list on purpose (`databases/mysql/property_db/V001__init.sql`). A guest who types "pet-friendly" gets it as a soft preference in the AI parser, which does not filter anything (`_PREFERENCES` in `services/ai-service/app/agents/requirements.py`).

| Layer | Change | File |
|---|---|---|
| Database | Insert `pet_friendly` into the `amenities` table. There is no migration runner: init scripts run only when the MySQL container is first created, so an existing database needs the new file applied by hand (command below). | new `databases/mysql/property_db/V002__add_pet_friendly.sql` |
| property-service | The amenity list is a `Literal` in the request models, not a read of the table, so it needs the new value or the API answers 422. | `services/property-service/app/models/property.py` (`Amenity`) |
| Search | Nothing: `amenities` in the search body already means "has all of them" (`repository/mysql.py`). | none |
| Cache | The search key contains a hash of the filters, so a pet-friendly search is a new key and cannot return an old answer. Listings that gain the amenity change through the normal update path, which bumps the city's namespace and publishes `property.updated`. | `services/property-service/app/cache.py` (no edit) |
| Event contracts | None: the payload schemas do not list amenity values (`shared/event-contracts/payloads.yaml`). | none |
| Frontend | The host editor and the guest account page each keep their own copy of the amenity list. Add the value and an icon. | `frontend/src/host/ListingEditor.tsx`, `frontend/src/pages/Account.tsx`, `frontend/src/ui/AmenityIcon.tsx` (**check** the icon map) |
| AI | To make "pet-friendly" a hard requirement instead of a soft preference, add it to `_AMENITIES` (the parser maps words to amenity names) and drop it from `_PREFERENCES`. The pool search then sends it as an amenity (since PR #165). | `services/ai-service/app/agents/requirements.py`, test `tests/test_parser.py` |
| Dashboard | None. The AI dashboard and the host dashboard do not group by amenity (**check** `services/analytics-service/app/domain/dashboards.py`). | none |
| API document | Add the value to the amenity list. | `docs/api-specification.md`, `docs/database-design.md` (contracts: change by pull request and tell every owner) |

Apply to a running database (container `rental-mysql`, password from `.env`):

```bash
docker exec -i rental-mysql mysql -uroot -p"$MYSQL_ROOT_PASSWORD" property_db < databases/mysql/property_db/V002__add_pet_friendly.sql
```

Prove it: search with `amenities: ["pet_friendly"]` returns only listings that have it; a repeat search is a cache hit; edit one listing and the next search is a miss with the new data (`scripts/demo_cache.sh`); `cd services/property-service && ../../.venv/bin/python -m pytest tests -q`; `cd services/ai-service && ../../.venv/bin/python -m pytest tests/test_parser.py -q`.

Honest note: `docs/database-design.md` section 9 says this change needs no code and that `scripts/migrate.py` applies migrations. Neither is true today (the amenity list is a `Literal`; there is no such script). This page is the accurate version.

## 2. Change the cancellation rule

The rule lives in `CANCELLATION_WINDOW_HOURS = 48` in `services/booking-service/app/domain/policy.py`, and **the frontend keeps its own copy** (`frontend/src/booking/GuestCancel.tsx`), so change both or the guest screen disagrees with the server. A guest may cancel a pending reservation at any time and a confirmed one until that many hours before check-in; a host may cancel a confirmed one at any time but must give a reason. The check is applied in `services/booking-service/app/domain/actions.py`, and its error message prints the constant.

| Question | Answer |
|---|---|
| Service and contract | booking-service. `POST /bookings/cancel` keeps its shape. The 409 message text changes with the number. |
| Events | None new. `booking.cancelled` is published as today; the waitlist worker reacts to it. |
| Database | No migration. |
| Cache | None. Cancelling releases nights through the availability ledger, which already bumps the search namespace. |
| Frontend | `frontend/src/booking/GuestCancel.tsx` exports its own `CANCELLATION_WINDOW_HOURS = 48`; edit it too (**check** `frontend/src/pages/TripsPage.tsx` for other uses). |
| Requirement text | `docs/requirements.md` BR-03 names 48 hours. |
| Tests | `cd services/booking-service && ../../.venv/bin/python -m pytest tests -q -k cancel` (**check** the exact test names). |

A different rule (for example a fee, or a different window for hosts) means editing `policy.py` and `actions.py`, and a fee also touches `price_breakdown` (BR-04) and the reservation contract.

## 3. Add a minimum host rating

There is no host rating field. Hosts have `response_rate` and `response_time`; ratings live on properties (`properties.rating`, kept by the rating updater from `review.created`), and reviews carry `host_id`. Ask which is meant:

* **Minimum property rating** (a guest filter): already supported. `min_rating` is in the search body (`services/property-service/app/models/search.py`) and the AI parser reads "rating at least 4.5". Only the UI control may be missing (**check** `frontend/src/search`).
* **Minimum host rating** (an average over the host's listings): new. The least-change option is a join in the search query on the host's listings' average, in `services/property-service/app/repository/mysql.py`, plus a `min_host_rating` field in `models/search.py`. The alternative is a stored `host_rating` column maintained by the rating updater (`workers/property-worker/property_rating.py`); that needs a migration and a backfill. Either way: the cache key already hashes all filters (no stale reads), the API document gains a field, and the dashboard needs no change.

## 4. Change the recommendation weights

Weights are constants, and the agents read an active version from the registry on every request, falling back to the constants when there is none:

* matcher `price_fit 0.35, amenity_fit 0.40, rating_fit 0.25` in `services/ai-service/app/agents/matcher.py`; value `rating_price_ratio 0.50, amenity_extras 0.30, review_confidence 0.20` in `value.py`; the risk agent's rule weights are in `docs/architecture.md` 5.2 (**check** where `risk.py` holds them).
* Without a restart: create a candidate version and promote it (`POST /ai/versions/{id}/promote`, header `X-Reviewer-Token`; `AI_REVIEWER_TOKEN` must be set on the ai-service). Promotion is manual by design and a candidate needs an evaluation first; `POST .../rollback` restores the previous one. Each opinion records the `agent_version` it used. Live check: `python -m app.harness.version_check --agent matcher` (`docs/evidence/S16/b1/`).
* With a restart: edit the constant and restart `agent-matcher` (`scripts/run_services.sh`).

| Question | Answer |
|---|---|
| Contract | None: the opinion payload already has `agent_version` and factor values that sum to the score. |
| Database | None. A new document in the Mongo `agent_versions` collection for the registry route. |
| Cache | None. Only the parser's semantic cache exists, and it does not hold scores. |
| Dashboard | The guest dashboard's average match score and the AI dashboard's disagreement size move. |
| Docs | `docs/architecture.md` 5.2 states the formulas. |
| Tests | `cd services/ai-service && ../../.venv/bin/python -m pytest tests/test_agents.py tests/test_versions.py -q`. A changed weight changes the golden scores, so expect `tests/golden_scoring.py` cases to need new expected values. |

Show the effect with the "why not" panel or `GET /ai/tasks/{id}/why-not/{property_id}`, which re-runs the scoring and reports the factor differences.

## Before and after any change

`make lint`, `make test`, `make test-services`, then the one check above. Contracts (`docs/api-specification.md`, `docs/kafka-event-contracts.md`, `docs/database-design.md`, `shared/event-contracts/`) change by pull request and every owner is told. Save the test output under `docs/evidence/` (project rule 2).
