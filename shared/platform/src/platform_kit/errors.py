"""Error classes a message handler raises to tell the platform what kind of failure happened (ADR-014)."""


class TransientError(Exception):
    """Temporary problem (DB deadlock/timeout, upstream 5xx, broker hiccup): the platform retries with backoff."""


class PermanentError(Exception):
    """Retrying cannot help (invalid reference, impossible request): the message goes to the dead-letter topic at once."""


class PublishError(Exception):
    """Kafka did not confirm delivery of a message."""
