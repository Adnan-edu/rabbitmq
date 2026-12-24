"""Priority demo tasks (5.5).

Two independent facts make priority work on RabbitMQ:

1. the queue is declared with ``x-max-priority`` (in ``routing.py``), and
2. the message carries a ``priority`` value — higher number = more urgent.

These tasks record ``label:priority`` in a Redis list so the *consumption*
order is observable after a demo run.

Correcting the chapter (errata E1): on RabbitMQ **higher numbers are more
urgent**. Redis uses the opposite convention.
"""

from __future__ import annotations

import os
from typing import Any

from celery_app.app import app
from celery_app.routing import BULK_PRIORITY, CRITICAL_PRIORITY, DEFAULT_PRIORITY

#: Redis list the demo appends to.
ENTRY_KEY = "celery_app:priority_entries"

#: Demo data must not accumulate forever.
ENTRY_TTL = 900


def _redis(client: Any = None):
    if client is not None:
        return client
    import redis

    return redis.Redis.from_url(
        os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    )


def record_entry(label: str, priority: int, client: Any = None, ttl: int = ENTRY_TTL) -> None:
    """Append ``label:priority`` to the demo list, bounded by a TTL.

    Args:
        label: Human-readable marker (``"bulk-1"``).
        priority: The priority the task ran at.
        client: Injectable Redis client (unit tests pass a fake).
        ttl: Seconds the list is kept.
    """
    store = _redis(client)
    store.rpush(ENTRY_KEY, f"{label}:{priority}")
    store.expire(ENTRY_KEY, ttl)


@app.task(name="celery_app.tasks.priority.critical_task")
def critical_task(label: str = "critical") -> dict:
    """Urgent work: confirmations, OTPs. Routed to ``high_priority``."""
    record_entry(label, CRITICAL_PRIORITY)
    return {"label": label, "priority": CRITICAL_PRIORITY, "lane": "high_priority"}


@app.task(name="celery_app.tasks.priority.normal_task")
def normal_task(label: str = "normal") -> dict:
    """Ordinary work: routed to ``default`` at the middle priority."""
    record_entry(label, DEFAULT_PRIORITY)
    return {"label": label, "priority": DEFAULT_PRIORITY, "lane": "default"}


@app.task(name="celery_app.tasks.priority.bulk_task")
def bulk_task(label: str = "bulk") -> dict:
    """Bulk work: reports, backfills. Routed to ``low_priority``."""
    record_entry(label, BULK_PRIORITY)
    return {"label": label, "priority": BULK_PRIORITY, "lane": "low_priority"}
