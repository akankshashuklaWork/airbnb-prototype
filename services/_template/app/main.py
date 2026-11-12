"""TEMPLATE service — copy this folder to services/<your-service>/ and rename.

    from api_contract import create_app, ApiError, ErrorCode, StrictModel, ok

Run locally (from the repo root, venv active):
    PYTHONPATH=shared/event-contracts/src:shared/platform/src:shared/api-contract/src \
      uvicorn services.<your-service>.app.main:app --port 8001 --reload
"""
from api_contract import create_app

# Add real dependency checks as your service gets them, e.g. {"mysql": check_mysql, "kafka": check_kafka}.
# Each check is a function that raises if the dependency is unreachable; /ready returns 503 until all pass.
app = create_app("template-service", readiness_checks={})

# Add routers from app/api/*.py here:
#   from .api import guests
#   app.include_router(guests.router)
