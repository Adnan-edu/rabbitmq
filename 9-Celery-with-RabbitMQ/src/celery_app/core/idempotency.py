"""Idempotency: make repeated execution of the same work a no-op.

At-least-once delivery means a task *will* occasionally run twice (worker
killed after the side effect, before the ack). A single Redis ``SET NX``
with a TTL is enough to detect the replay:

    if not once(task_id):
        return {"skipped": "already processed"}

Celery is deliberately not imported here: this is a plain library the tasks
(and any other producer) can use.
"""

from __future__ import annotations

import os
from typing import Any

#: Prefix that keeps dedupe keys distinguishable from Celery's own keys.
KEY_PREFIX = "celery_once:"

#: Default dedupe window, in seconds.
DEFAULT_TTL = 3600

_client: Any = None


def _default_client():
    """Return a lazily created Redis client for the configured backend."""
    global _client
    if _client is None:
        import redis

        _client = redis.Redis.from_url(
            os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
        )
    return _client


def once(key: str, ttl: int = DEFAULT_TTL, client: Any = None) -> bool:
    """Claim ``key`` for ``ttl`` seconds.

    Args:
        key: Dedupe key — usually the Celery task id, or a business key such
            as ``f"nightly-report:{date}"``.
        ttl: How long the claim is remembered, in seconds. Bounds Redis memory
            and lets a genuinely new run of the same logical job proceed.
        client: Injectable Redis client (tests pass a fake).

    Returns:
        ``True`` the first time the key is seen (the caller should do the
        work); ``False`` for every replay within the TTL window.
    """
    redis = client if client is not None else _default_client()
    return bool(redis.set(f"{KEY_PREFIX}{key}", "1", nx=True, ex=ttl))


__all__ = ["DEFAULT_TTL", "KEY_PREFIX", "once"]
