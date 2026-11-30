from __future__ import annotations

import signal
import threading

from platform_kit import ConsumerRunner

from ..config import load_settings
from .ai_approvals_factory import GROUP, TOPICS, build_processor


def main() -> None:
    settings = load_settings()
    processor = build_processor(settings)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    runner = ConsumerRunner(settings.kafka_bootstrap, GROUP, TOPICS, processor,
                            extra_config={"auto.offset.reset": "earliest"})
    try:
        runner.run(stop.is_set)
    finally:
        runner.close()


if __name__ == "__main__":
    main()
