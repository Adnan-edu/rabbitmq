"""Periodic tasks: safe to run twice (chapter 5.9).

Beat can restart, a schedule can be re-sent, an operator can trigger the task
by hand — so every periodic task claims an idempotency key per *slot* (the
minute, or the date for daily work). Running the same slot twice is a no-op.

The ``cleanup`` task also retries: a transient dependency failure must not mean
"wait until tomorrow".
"""

from __future__ import annotations

import datetime as dt

from celery_app.app import app
from celery_app.core.counters import record_execution
from celery_app.core.idempotency import once
from celery_app.core.retry import backoff
from celery_app.tasks.system import next_attempt

#: Idempotency window for a minute-scoped job.
HEARTBEAT_TTL = 120
CLEANUP_TTL = 24 * 3600
DAILY_TTL = 48 * 3600

#: Counter key the Beat test reads (``execution_count("heartbeat")``).
HEARTBEAT_COUNTER_ID = "heartbeat"


def _minute_slot() -> str:
    """Return the current UTC minute as ``YYYY-MM-DDTHH:MM``."""
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")


def _day_slot() -> str:
    """Return the current UTC date as ``YYYY-MM-DD``."""
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


def _redis():
    """Return the dedupe store (monkeypatched to a fake in unit tests)."""
    from celery_app.core.idempotency import _default_client

    return _default_client()


@app.task(name="celery_app.tasks.periodic.heartbeat")
def heartbeat(slot: str | None = None) -> dict:
    """Record one liveness tick per minute.

    The execution counter is bumped *before* the dedupe check so monitoring
    still sees every scheduled run (useful to prove Beat is alive).

    Args:
        slot: Override the time slot (tests and manual runs).

    Returns:
        ``{"slot", "skipped"}`` — ``skipped`` is true for a repeated slot.
    """
    resolved = slot or _minute_slot()
    record_execution(HEARTBEAT_COUNTER_ID, client=_redis())

    if not once(f"heartbeat:{resolved}", ttl=HEARTBEAT_TTL, client=_redis()):
        return {"slot": resolved, "skipped": True}
    return {"slot": resolved, "skipped": False}


@app.task(
    bind=True,
    max_retries=3,
    default_retry_delay=1,
    name="celery_app.tasks.periodic.cleanup",
)
def cleanup(
    self,
    bucket: str = "tmp",
    slot: str | None = None,
    fail_times: int = 0,
) -> dict:
    """Delete stale artefacts from ``bucket``, once per slot.

    ``fail_times`` exists to demonstrate retries on a scheduled task: the
    transient failure is raised *before* the idempotency claim, so a retry can
    still do the work.

    Args:
        bucket: Storage bucket/path to clean.
        slot: Override the time slot.
        fail_times: Number of attempts that fail with a transient error.

    Returns:
        ``{"bucket", "slot", "skipped", "attempts"}``.
    """
    resolved = slot or _minute_slot()
    attempt = next_attempt(f"cleanup:{bucket}:{resolved}")

    if attempt <= int(fail_times):
        raise self.retry(
            exc=RuntimeError(f"cleanup dependency unavailable (attempt {attempt})"),
            countdown=backoff(self.request.retries, jitter=True),
        )

    key = f"cleanup:{bucket}:{resolved}"
    if not once(key, ttl=CLEANUP_TTL, client=_redis()):
        return {"bucket": bucket, "slot": resolved, "skipped": True, "attempts": attempt}

    return {"bucket": bucket, "slot": resolved, "skipped": False, "attempts": attempt}


@app.task(bind=True, name="celery_app.tasks.periodic.daily_report")
def daily_report(self, day: str | None = None) -> dict:
    """Build the daily report once per UTC day.

    Args:
        day: Override the date (``YYYY-MM-DD``).

    Returns:
        ``{"day", "skipped"}``.
    """
    resolved = day or _day_slot()

    if not once(f"daily_report:{resolved}", ttl=DAILY_TTL, client=_redis()):
        return {"day": resolved, "skipped": True}
    return {"day": resolved, "skipped": False}
