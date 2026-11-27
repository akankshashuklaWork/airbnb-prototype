"""Test harness: the REAL booking-worker process with optional, deliberate fault injection (never imported by the service).

It runs exactly what `python -m app.worker.run` runs (app.worker.run.main), after patching ONE method of the repository so a
test can make the process die at a precise moment, the way a power cut or `kill -9` would (os._exit: no cleanup, no flush,
no offset commit):

    CRASH_AT=before_write    CRASH_ON_NTH=5   die at the 5th message, BEFORE its database transaction
    CRASH_AT=after_write     CRASH_ON_NTH=5   die at the 5th message, AFTER its database commit, BEFORE the offset commit
    SLOW_MS=40                                wait 40 ms before every save (so a test can stop it mid-stream)

Everything else (consumer, retry, DLQ, idempotency, manual offset commit) is the production code.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # services/booking-service, so `app` imports

from app.repository.reservations_mysql import MySQLReservationRepository  # noqa: E402
from app.worker import run  # noqa: E402

CRASH_AT = os.environ.get("CRASH_AT", "")
NTH = int(os.environ.get("CRASH_ON_NTH", "0"))
SLOW = float(os.environ.get("SLOW_MS", "0")) / 1000
_calls = {"n": 0}
_real_save = MySQLReservationRepository.save_outcome


def _save_outcome(self, outcome, consumer_group):
    _calls["n"] += 1
    if SLOW:
        time.sleep(SLOW)
    if CRASH_AT == "before_write" and _calls["n"] == NTH:
        print(f"CRASH before the database write (message {NTH})", flush=True)
        os._exit(137)
    result = _real_save(self, outcome, consumer_group)
    if CRASH_AT == "after_write" and _calls["n"] == NTH:
        print(f"CRASH after the database commit, before the offset commit (message {NTH})", flush=True)
        os._exit(137)
    return result


MySQLReservationRepository.save_outcome = _save_outcome

if __name__ == "__main__":
    run.main()
