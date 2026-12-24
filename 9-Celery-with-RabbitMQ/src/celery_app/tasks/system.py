"""System tasks: the cheapest possible round-trips.

These tasks are the "verify the setup" surface (Chapter 5.1): if ``ping``
comes back, the broker, the worker and the result backend are all alive.
The long-running and progress-reporting tasks live here too (5.4).
"""

from __future__ import annotations

import os
import time

from celery_app.app import app
from celery_app.core.retry import backoff


@app.task(name="celery_app.tasks.system.ping")
def ping() -> str:
    """Return ``"pong"``.

    Used by ``scripts/verify_setup.sh`` and the ``inspect ping`` workflow.
    """
    return "pong"


@app.task(name="celery_app.tasks.system.echo")
def echo(payload):
    """Return ``payload`` unchanged.

    Proves the JSON round-trip: the worker decodes the message and the
    backend re-encodes the return value, so a value that survives this task
    is JSON-serializable end to end.

    Args:
        payload: Any JSON-safe value (dict, list, str, int, float, bool, None).

    Returns:
        The same payload.
    """
    return payload


@app.task(
    name="celery_app.tasks.system.slow_task",
    soft_time_limit=2,
    time_limit=5,
)
def slow_task(seconds: float = 3.0) -> dict:
    """Sleep for ``seconds`` to demonstrate long-running work and time limits.

    Per-task limits (5.8): the soft limit raises ``SoftTimeLimitExceeded``
    inside the task so it can clean up; the hard limit kills the worker child.
    Note there is no ``hard_time_limit`` task option (errata E3) — it is
    ``time_limit``.

    Args:
        seconds: How long the task should appear to work for.

    Returns:
        ``{"slept": <float>}``.
    """
    time.sleep(float(seconds))
    return {"slept": float(seconds)}


@app.task(bind=True, name="celery_app.tasks.system.progress_task")
def progress_task(self, steps: int = 5, delay: float = 0.2) -> dict:
    """Report progress through ``update_state(state="PROGRESS", meta=...)``.

    ``AsyncResult.info`` then exposes ``{"current": n, "total": n}`` while the
    task runs, which is what a UI polls (5.4).

    Args:
        steps: Number of progress steps.
        delay: Seconds to sleep between steps.

    Returns:
        ``{"current": steps, "total": steps}`` as the final result.
    """
    total = int(steps)
    for current in range(1, total + 1):
        time.sleep(float(delay))
        self.update_state(
            state="PROGRESS", meta={"current": current, "total": total}
        )
    return {"current": total, "total": total}


# ---------------------------------------------------------------------------
# Failure injection and retries (5.6)
# ---------------------------------------------------------------------------

#: Redis key holding the attempt counter for ``fail_then_succeed``.
ATTEMPT_KEY = "celery_app:attempts:{key}"

#: Redis list recording successful runs of ``stale_task``.
STALE_KEY = "celery_app:stale_executions"

_ATTEMPT_TTL = 3600


def _redis(client=None):
    if client is not None:
        return client
    import redis

    return redis.Redis.from_url(
        os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    )


def next_attempt(key: str, client=None, ttl: int = _ATTEMPT_TTL) -> int:
    """Increment and return the attempt counter for ``key``, with a TTL.

    Args:
        key: Business key identifying this logical job.
        client: Injectable Redis client (unit tests pass a fake).
        ttl: Seconds the counter lives, so a rerun starts from zero.

    Returns:
        The 1-based attempt number.
    """
    store = _redis(client)
    redis_key = ATTEMPT_KEY.format(key=key)
    attempt = int(store.incr(redis_key))
    if attempt == 1:
        store.expire(redis_key, ttl)
    return attempt


@app.task(
    bind=True,
    max_retries=5,
    default_retry_delay=1,
    name="celery_app.tasks.system.fail_then_succeed",
)
def fail_then_succeed(self, key: str, fail_times: int = 2) -> dict:
    """Fail ``fail_times`` times, then succeed — with exponential backoff.

    Demonstrates retry basics (``bind=True`` + ``self.retry``) and the
    "transient vs permanent" rule: this failure is worth retrying, so the task
    raises ``self.retry``, which publishes a *new* message after a delay
    instead of hot-looping.

    Args:
        key: Business key; each key has its own attempt counter.
        fail_times: How many attempts fail before the task succeeds.

    Returns:
        ``{"key", "attempts"}``.
    """
    attempt = next_attempt(key)
    if attempt <= int(fail_times):
        raise self.retry(
            exc=RuntimeError(f"transient failure on attempt {attempt}"),
            countdown=backoff(self.request.retries, jitter=True),
        )
    return {"key": key, "attempts": attempt}


@app.task(name="celery_app.tasks.system.always_fails")
def always_fails(reason: str = "permanent failure: this task always fails") -> None:
    """Fail permanently, so the message ends up in ``dead_letter`` (5.6).

    No ``self.retry``: a permanent error must fail fast. With
    ``task_acks_on_failure=False`` + a DLX on the queue, RabbitMQ moves the
    message to ``dead_letter`` for inspection instead of retrying it forever.
    """
    raise RuntimeError(reason)


@app.task(name="celery_app.tasks.system.stale_task")
def stale_task(label: str) -> dict:
    """Record that it ran, so a test can prove an expired message never ran.

    The *publisher* sets ``expires=``; RabbitMQ drops the message when the TTL
    passes, so this record only appears for work that arrived in time.

    Args:
        label: Marker written to the ``STALE_KEY`` list.

    Returns:
        ``{"label": label}``.
    """
    store = _redis()
    store.rpush(STALE_KEY, label)
    store.expire(STALE_KEY, _ATTEMPT_TTL)
    return {"label": label}


