"""Shared helpers for the integration and e2e suites.

Celery and pika are imported *inside* the functions so that unit tests can
import this module without opening a broker connection or paying the import
cost.
"""

from __future__ import annotations

import os
import pathlib
import time
from typing import Any, Callable, Iterable

#: Repository-relative paths used by the tests and the helper scripts.
PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG_DIR = PROJECT_ROOT / "logs"

#: The log file ``scripts/start_worker.sh`` writes; ``test_failure_logged`` reads it.
WORKER_LOG = LOG_DIR / "worker.log"

#: Every lane declared in ``celery_app.routing`` (PLANS.md §4).
DEFAULT_QUEUES: tuple[str, ...] = (
    "default",
    "high_priority",
    "low_priority",
    "io",
    "cpu",
    "dead_letter",
)


class TaskTimeout(TimeoutError):
    """A task did not become ready within the requested timeout."""


def wait_for_result(
    task: Any,
    timeout: float = 30.0,
    poll_interval: float = 0.25,
    sleep: Callable[[float], None] = time.sleep,
    monotonic: Callable[[], float] = time.monotonic,
) -> Any:
    """Poll ``task.ready()`` until it is true or the deadline passes.

    A fixed ``sleep`` is never used for correctness: poll intervals are
    bounded by a deadline, so a slow worker fails fast instead of hanging.

    Args:
        task: An ``AsyncResult`` (or any object exposing ``ready()``).
        timeout: Maximum seconds to wait.
        poll_interval: Seconds between polls.
        sleep: Injectable sleep function (unit tests pass a fake).
        monotonic: Injectable clock (unit tests pass a fake).

    Returns:
        The same task object, now ready.

    Raises:
        TaskTimeout: If the task is not ready within ``timeout`` seconds.
    """
    deadline = monotonic() + timeout
    while True:
        if task.ready():
            return task
        if monotonic() >= deadline:
            raise TaskTimeout(
                f"task {getattr(task, 'id', task)!r} was not ready within {timeout}s "
                f"(state={getattr(task, 'state', 'unknown')})"
            )
        sleep(poll_interval)


def wait_for_states(
    task: Any,
    states: Iterable[str],
    timeout: float = 30.0,
    poll_interval: float = 0.1,
) -> list[str]:
    """Poll ``task.state`` and return every state observed until a match.

    Used by the progress / ``STARTED`` tests, which must observe a transient
    state rather than only the final one.

    Raises:
        TaskTimeout: If none of ``states`` is observed within ``timeout``.
    """
    wanted = {state.upper() for state in states}
    seen: list[str] = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = str(task.state).upper()
        if state not in seen:
            seen.append(state)
        if state in wanted:
            return seen
        time.sleep(poll_interval)
    raise TaskTimeout(f"none of {sorted(wanted)} observed for {task.id}; saw {seen}")


def connection_parameters():
    """Build pika parameters from ``CELERY_BROKER_URL``/``CELERY_TLS``/``RABBITMQ_*``."""
    from celery_app.pika_connection import connection_parameters as _parameters

    return _parameters()


def _open_channel():
    """Return ``(connection, channel)`` against the configured broker."""
    import pika

    connection = pika.BlockingConnection(connection_parameters())
    return connection, connection.channel()


def _close(channel, connection=None) -> None:
    try:
        channel.close()
    except Exception:  # pragma: no cover - already closed by the broker
        pass
    if connection is not None:
        try:
            connection.close()
        except Exception:  # pragma: no cover
            pass


def queue_depth(
    queue: str, channel_factory: Callable[[], Any] | None = None
) -> int | None:
    """Return the number of ready messages in ``queue``, or ``None`` if absent.

    Delegates to ``scripts.check_queues`` so the CLI, the harness and the
    tests share one implementation (one behaviour, three callers).
    """
    from scripts.check_queues import queue_depth as _queue_depth

    return _queue_depth(queue, channel_factory=channel_factory)


def purge_queues(
    queues: Iterable[str] | None = None,
    channel_factory: Callable[[], Any] | None = None,
) -> dict[str, int | None]:
    """Purge every lane so one test cannot inherit another test's messages.

    Each queue is purged on its own channel: a missing queue closes the
    channel (``ChannelClosedByBroker``), and a shared channel would then
    break every subsequent purge.

    Args:
        queues: Queue names to purge; defaults to :data:`DEFAULT_QUEUES`.
        channel_factory: Injectable channel factory for unit tests.

    Returns:
        ``{queue: purged_message_count}``; ``None`` when the queue is missing.
    """
    names = list(queues if queues is not None else DEFAULT_QUEUES)
    factory = channel_factory or _open_channel

    counts: dict[str, int | None] = {}
    for name in names:
        channel = factory()
        connection = None
        if isinstance(channel, tuple):
            connection, channel = channel
        try:
            purged = channel.queue_purge(queue=name)
            counts[name] = int(getattr(purged, "message_count", 0))
        except Exception:
            counts[name] = None
        finally:
            _close(channel, connection)
    return counts


def redis_client(database: int = 0):
    """Return a Redis client for the configured backend."""
    import redis

    return redis.Redis.from_url(
        os.getenv("CELERY_RESULT_BACKEND", f"redis://localhost:6379/{database}")
    )


def broker_reachable(timeout: float = 2.0) -> bool:
    """Best-effort check used by fixtures to skip e2e with a clear reason."""
    import socket

    from celery_app.pika_connection import broker_address

    host, port, _tls = broker_address()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def redis_reachable(timeout: float = 2.0) -> bool:
    """Best-effort check for the result backend."""
    import socket
    import urllib.parse

    url = urllib.parse.urlparse(
        os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    )
    host = url.hostname or "localhost"
    port = url.port or 6379
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False
