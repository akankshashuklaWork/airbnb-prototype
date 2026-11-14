#!/bin/sh
# Runs every service's tests, one pytest process per service: each service has its own package called `app`,
# so two services cannot be collected in the same process. Integration tests inside a service skip themselves
# unless their database is reachable (MySQL) or opted in (MONGO_URI), so this is safe with or without the stack.
# Usage (repo root):  sh scripts/run_service_tests.sh
status=0
found=0
for dir in services/*/tests; do
  ls "$dir"/test_*.py >/dev/null 2>&1 || continue  # only folders that really contain tests
  found=1
  echo "=== $(dirname "$dir")"
  python -m pytest "$dir" -q || status=1
done
[ "$found" = 1 ] || echo "no service tests yet"
exit $status
