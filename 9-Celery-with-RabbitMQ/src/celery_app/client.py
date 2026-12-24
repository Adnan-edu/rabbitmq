"""Producer-side helpers: submit a task, wait for its result.

A producer publishes by *task name* (``app.send_task``), so importing this
module never registers or runs worker code. The app is resolved lazily and
can be injected, which keeps the unit tests offline and fast.
"""

from __future__ import annotations

import time
from typing import Any, Sequence

#: Default seconds ``wait`` blocks before giving up.
DEFAULT_TIMEOUT = 30.0

#: Default seconds between ``AsyncResult.ready()`` polls.
DEFAULT_POLL_INTERVAL = 0.25


def _resolve_app(app: Any = None):
    """Return the injected app, or the canonical ``celery_app.app``."""
    if app is not None:
        return app
    from celery_app.app import app as celery_app

    return celery_app


def submit(
    task: Any,
    args: Sequence[Any] | None = None,
    kwargs: dict[str, Any] | None = None,
    app: Any = None,
    **options: Any,
) -> str:
    """Publish a task and return its id.

    Args:
        task: A registered task name (``"celery_app.tasks.math.add"``) or a
            ``celery.Signature``.
        args: Positional arguments; must be JSON-serializable.
        kwargs: Keyword arguments; must be JSON-serializable.
        app: Celery app to use (defaults to the canonical app).
        **options: Publish options passed to Celery — ``queue``,
            ``priority``, ``countdown``, ``expires``, ``headers``,
            ``correlation_id``, ...

    Returns:
        The broker-assigned task id (also the idempotency key).
    """
    celery_app = _resolve_app(app)

    if not isinstance(task, str):
        # A Signature already carries its own task name and arguments.
        return task.apply_async(**options).id

    async_result = celery_app.send_task(
        task,
        args=tuple(args or ()),
        kwargs=dict(kwargs or {}),
        **options,
    )
    return async_result.id


def wait(
    task_id: str,
    timeout: float = DEFAULT_TIMEOUT,
    poll_interval: float = DEFAULT_POLL_INTERVAL,
    app: Any = None,
):
    """Poll until the task is ready and return its ``AsyncResult``.

    Polling beats a blocking ``get()`` for a CLI: it can print progress and
    never hangs a script forever without a deadline.

    Args:
        task_id: Id returned by :func:`submit`.
        timeout: Maximum seconds to wait.
        poll_interval: Seconds between polls.
        app: Celery app to use (defaults to the canonical app).

    Returns:
        The ready ``AsyncResult``; read ``.state`` / ``.result`` from it.

    Raises:
        TimeoutError: If the task is not ready within ``timeout`` seconds.
    """
    result = _resolve_app(app).AsyncResult(task_id)
    deadline = time.monotonic() + timeout
    while not result.ready():
        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"task {task_id} was not ready within {timeout}s "
                f"(state={result.state})"
            )
        time.sleep(poll_interval)
    return result


def wait_progress(
    task_id: str,
    timeout: float = 60.0,
    poll_interval: float = 0.2,
    app: Any = None,
    on_update: Any = None,
):
    """Poll ``AsyncResult.info`` and render progress as ``current/total``.

    Args:
        task_id: The id returned by :func:`submit`.
        timeout: Maximum seconds to wait.
        poll_interval: Seconds between polls.
        app: Celery app to use (defaults to the canonical app).
        on_update: Optional ``callable(current, total)``; defaults to printing.

    Returns:
        The ready ``AsyncResult``.

    Raises:
        TimeoutError: If the task is not ready within ``timeout`` seconds.
    """
    result = _resolve_app(app).AsyncResult(task_id)
    deadline = time.monotonic() + timeout
    last_seen: tuple | None = None
    render = on_update or (lambda current, total: print(f"{current}/{total}"))

    while time.monotonic() < deadline:
        meta = result.info
        if isinstance(meta, dict) and "current" in meta:
            snapshot = (meta.get("current"), meta.get("total"))
            if snapshot != last_seen:
                last_seen = snapshot
                render(*snapshot)
        if result.ready():
            return result
        time.sleep(poll_interval)

    raise TimeoutError(
        f"task {task_id} did not finish within {timeout}s (state={result.state})"
    )


#: Fields ``status()`` returns. One shape for the CLI, the tests and any UI.
STATUS_FIELDS = (
    "task_id",
    "state",
    "result",
    "error",
    "traceback",
    "name",
    "args",
    "queue",
    "worker",
    "date_done",
)


def _error_summary(info: Any) -> str | None:
    """Render an exception as ``Type: message``; ``None`` for non-errors."""
    if isinstance(info, BaseException):
        return f"{type(info).__name__}: {info}"
    return None


def _task_meta(result: Any) -> dict:
    """Return the full task meta, falling back to ``info`` for fakes.

    ``AsyncResult.info`` is only the *result value*; the extended fields
    (``name``, ``worker``, ``queue``, ``date_done``, ``traceback``) live in the
    task meta that ``result_extended`` stores in the backend.
    """
    getter = getattr(result, "_get_task_meta", None)
    if callable(getter):
        try:
            meta = getter()
            if isinstance(meta, dict):
                return meta
        except Exception:  # pragma: no cover - backend hiccup, report what we can
            pass

    info = getattr(result, "info", None)
    return info if isinstance(info, dict) else {}


def status(task_id: str, app: Any = None) -> dict:
    """Return a stable, JSON-safe description of a task's state.

    This is the *only* place Celery's task meta is translated into the public
    shape: the CLI, the tests and any HTTP adapter consume this dict instead of
    poking at ``AsyncResult`` internals (and get the same answer everywhere).

    Args:
        task_id: The id returned by :func:`submit`.
        app: Celery app to use (defaults to the canonical app).

    Returns:
        A dict with :data:`STATUS_FIELDS`: ``state`` (``PENDING``, ``STARTED``,
        ``PROGRESS``, ``SUCCESS``, ``FAILURE``, ``RETRY``, ``REVOKED``),
        ``result`` for successes, ``error``/``traceback`` for failures, and the
        ``name``/``args``/``queue``/``worker``/``date_done`` recorded by
        ``result_extended``.
    """
    result = _resolve_app(app).AsyncResult(task_id)
    info = getattr(result, "info", None)
    meta = _task_meta(result)
    state = str(result.state)

    value = meta.get("result")
    if value is None and state == "SUCCESS":
        # Backends that do not return extended meta store just the value.
        value = info if not isinstance(info, BaseException) else None

    return {
        "task_id": task_id,
        "state": state,
        "result": value if state == "SUCCESS" else None,
        "error": _error_summary(meta.get("result")) or _error_summary(info),
        "traceback": meta.get("traceback") or getattr(result, "traceback", None),
        "name": meta.get("name"),
        "args": meta.get("args"),
        "queue": meta.get("queue"),
        "worker": meta.get("worker"),
        "date_done": meta.get("date_done"),
    }


def revoke(task_id: str, terminate: bool = False, app: Any = None) -> None:
    """Cancel a task.

    Args:
        task_id: Task id to cancel.
        terminate: Also kill it if a worker is already running it. Terminating
            a prefork child is safe; terminating a threads/greenlet pool task
            is not, so use it deliberately.
        app: Celery app to use (defaults to the canonical app).
    """
    _resolve_app(app).control.revoke(task_id, terminate=terminate)


def forget(task_id: str, app: Any = None) -> None:
    """Delete a stored result from the backend.

    Results expire on their own (``result_expires``), but a UI that has shown a
    result may want it gone immediately (5.7).
    """
    _resolve_app(app).AsyncResult(task_id).forget()


__all__ = [
    "DEFAULT_POLL_INTERVAL",
    "DEFAULT_TIMEOUT",
    "STATUS_FIELDS",
    "forget",
    "revoke",
    "status",
    "submit",
    "wait",
    "wait_progress",
]


