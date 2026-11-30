# Cache demo: wait for the invalidator before searching again

`scripts/demo_cache.sh` showed a MISS where it promises a HIT in both runs made before this change. Creating the listing and changing its price each bump the city's cache version twice: once in property-service right after the commit, and once later in the cache-invalidator worker when it consumes the Kafka event. When the worker's bump landed just after a search had cached its result, the next search missed. Stale data was never returned; only the demo's expected HIT was unreliable.

Change: the script waits 2 seconds after creating the listing and after the price update, and says so on screen, so the worker's bump lands before the next search.

`runs.txt`: five runs after the change, each MISS, HIT, then MISS with the new price, HIT. Before it, two runs on 2026-11-30 gave MISS MISS MISS HIT and MISS HIT MISS MISS.
