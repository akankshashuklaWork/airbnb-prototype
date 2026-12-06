"""Race claim_next from many threads many times and count what comes back: claims, nothing, or a MySQL error."""
import sys, threading, uuid, collections
from concurrent.futures import ThreadPoolExecutor
import pymysql
sys.path.insert(0, "tests")
import test_waitlist_mysql as t

repo = t.MySQLWaitlistRepository(t.SETTINGS)
rounds, workers, waiters = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
outcome = collections.Counter(); wrong = 0
for _ in range(rounds):
    prop = "stress-" + uuid.uuid4().hex[:10]
    ids = {t.join(repo, prop, f"g{n}")["waitlist_id"] for n in range(waiters)}
    barrier = threading.Barrier(workers)
    def claim(_):
        barrier.wait()
        try:
            return repo.claim_next(prop, t.CHECK_IN, t.CHECK_OUT, "reservation-t", "trace-t", set())
        except pymysql.err.OperationalError as exc:
            return ("ERR", exc.args[0])
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(claim, range(workers)))
    errors = [r for r in results if isinstance(r, tuple)]
    won = [r["waitlist_id"] for r in results if isinstance(r, dict)]
    for e in errors: outcome[f"MySQL error {e[1]}"] += 1
    if len(set(won)) != len(won): wrong += 1
    outcome["rounds where every waiter was claimed once"] += int(sorted(won) == sorted(ids))
    c = repo.connect()
    with c.cursor() as cur:
        cur.execute("DELETE FROM waitlist_entries WHERE property_id=%s", (prop,)); cur.execute("DELETE FROM outbox_events WHERE msg_key=%s", (prop,))
    c.commit(); c.close()
print(dict(outcome), "| rounds with a waiter claimed twice:", wrong, "| rounds:", rounds, "workers:", workers, "waiters:", waiters)
