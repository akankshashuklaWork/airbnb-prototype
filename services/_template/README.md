# Service template

Copy to `services/<name>/` (e.g. `services/user-service/`) and rename `template-service` in `app/main.py`.

## Structure (professor requirement R-3.4: model + data-access layer separate from handlers)
```
app/
  main.py          create_app(...) + include routers
  api/             route handlers ONLY: parse request -> call domain -> build response (no SQL here)
  domain/          business rules (pure Python; unit-test this the most)
  repository/      data-access layer: the only place that talks to MySQL/Mongo/Redis
  models/          Pydantic request/response models (extend api_contract.StrictModel) and DB entities
  events/          Kafka producers/consumers for this service (use platform_kit; envelopes from event_contracts)
tests/
  test_routes.py   route-conformance test (below) + contract tests per endpoint
```

## What you get for free from `create_app`
Standard error body for every failure · `X-Trace-Id` accepted/created/echoed · `GET /health` · `GET /ready` (503 until
your dependency checks pass) · JSON validation errors as 422 with a per-field list · malformed JSON as 400 · no stack traces
in responses.

## Rules
* Endpoint names, request/response fields and error codes come from `docs/api-specification.md` — do not invent others.
* Raise `ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "...")` etc.; never return ad-hoc error JSON.
* Return success with `ok(request, data)` (lists: `paged(...)`). Copy `get_trace_id(request)` into every event you publish.
* Request models extend `StrictModel` (unknown fields are rejected).
* Routes added with `app.include_router(...)` are checked too (the helper understands FastAPI 0.162's included-router
  wrapper; if a future FastAPI changes it, the helper raises an error instead of quietly seeing fewer routes).
* Add your route-conformance test:

```python
from api_contract.conformance import compare_routes, load_endpoints
from app.main import app

def test_routes_match_api_spec():
    missing, extra = compare_routes(app, load_endpoints("booking-service"))
    assert not missing and not extra
```
