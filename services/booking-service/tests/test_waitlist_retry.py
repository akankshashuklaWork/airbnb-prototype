"""A waitlist transaction that MySQL picks as a deadlock victim is run again (it was rolled back whole)."""
from __future__ import annotations

import pymysql
import pytest
from app.repository import waitlist
from app.repository.waitlist import MySQLWaitlistRepository


class Flaky(MySQLWaitlistRepository):
    def __init__(self, failures, code=1213):
        self.calls, self.failures, self.code = 0, failures, code

    @waitlist._retry_on_conflict
    def claim_next(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise pymysql.err.OperationalError(self.code, "Deadlock found when trying to get lock")
        return "claimed"


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(waitlist.time, "sleep", lambda _: None)


@pytest.mark.parametrize("code", [1213, 1205])
def test_a_deadlock_or_lock_timeout_is_retried_until_it_succeeds(code):
    repo = Flaky(failures=2, code=code)
    assert repo.claim_next() == "claimed" and repo.calls == 3


def test_a_conflict_that_keeps_happening_is_raised_after_the_last_attempt():
    repo = Flaky(failures=99)
    with pytest.raises(pymysql.err.OperationalError):
        repo.claim_next()
    assert repo.calls == waitlist.MAX_TX_ATTEMPTS


def test_any_other_database_error_is_raised_at_once():
    repo = Flaky(failures=99, code=2003)  # cannot connect: running it again would not help
    with pytest.raises(pymysql.err.OperationalError):
        repo.claim_next()
    assert repo.calls == 1


def test_every_transactional_method_of_the_repository_retries():
    names = ["join", "by_guest", "get", "leave", "accept", "claim_next", "offering", "offering_properties",
             "mark_offered", "reset_offer", "claim_expired", "releasing", "finish_release"]
    assert all(hasattr(getattr(MySQLWaitlistRepository, name), "__wrapped__") for name in names)
