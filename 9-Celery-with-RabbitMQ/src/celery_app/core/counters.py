"""Execution counters (5.8).

"Exactly once" is not something a broker promises; it is something the system
must be able to *observe*. Each execution bumps a Redis counter keyed by the
task id, so a burst test can prove a message was executed once — not twice
because of a redelivery, and not zero times because of a routing mistake.
"""

from __future__ import annotations

import os
from typing import Any

#: Counter key per task id.
EXECUTION_KEY = "celery_app:executions:{task_id}"

#: Counters are diagnostics, not data: they expire.
EXECUTION_TTL = 3600


def _client(client: Any = None):
    if client is not None:
        return client
    import redis

    return redis.Redis.from_url(
        os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    )


def record_execution(task_id: str | None, client: Any = None, ttl: int = EXECUTION_TTL) -> int:
    """Bump the execution counter for ``task_id`` and return the new value."""
    store = _client(client)
    key = EXECUTION_KEY.format(task_id=task_id or "no-id")
    value = int(store.incr(key))
    if value == 1:
        store.expire(key, ttl)
    return value


def execution_count(task_id: str, client: Any = None) -> int:
    """Return how many times ``task_id`` has executed (0 if never)."""
    store = _client(client)
    return int(store.get(EXECUTION_KEY.format(task_id=task_id)) or 0)


__all__ = ["EXECUTION_KEY", "EXECUTION_TTL", "execution_count", "record_execution"]
