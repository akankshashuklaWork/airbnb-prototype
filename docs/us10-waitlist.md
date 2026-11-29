# US-10 waitlist

The waitlist is FIFO for overlapping stays. Joining stores the guest count and is allowed only when the full requested range is unavailable. The worker offers only a stay it can reserve in full.

An offer reserves the exact stay in the property availability ledger for 15 minutes. Accepting submits a standard booking request with the stored guest count and the active hold's reservation ID. Host approval and instant-book behavior remain unchanged. Leaving an active offer releases its hold and advances the queue. An expired offer releases its hold and advances the queue.

The worker consumes `booking.cancelled`, reservation `availability.updated`, and `waitlist.expired`. It also scans for expired or unfinished offer transitions so a restart does not lose progress. The `availability.updated` event handles the interval between a committed cancellation and the property ledger release.

For a fresh database volume, Compose applies the booking database V002 script after V001. For an existing volume, run `python scripts/migrate_waitlist.py` from the repository root before starting the services. The migration reads `MYSQL_PORT` and `MYSQL_ROOT_PASSWORD` from the environment or the root `.env` file. It uses the Compose defaults when those values are unset.

`scripts/run_services.sh` starts `waitlist-worker` with the booking API, booking worker, and outbox relay. The frontend shows join and offer actions in the property booking card and the guest Trips page.
