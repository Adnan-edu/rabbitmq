"""Structured logging and task lifecycle hooks (5.4).

Three things are wired here:

* a log format that carries ``task_id`` and ``task_name`` on every task line,
  so a log line can be joined with the producer's ``correlation_id``;
* one handler per lifecycle signal (``prerun``, ``postrun``, ``failure``,
  ``retry``) instead of ``print()`` calls scattered through tasks;
* idempotent installation: calling :func:`install` twice must not duplicate
  log lines.
"""

from __future__ import annotations

import logging
import os
import time
from logging.config import dictConfig
from typing import Any

LOGGER_NAME = "celery_app"

#: Task log line: id + name + correlation id make a task traceable end to end.
TASK_LOG_FORMAT = (
    "%(asctime)s %(levelname)s [%(task_id)s] %(task_name)s %(message)s"
)

#: Worker log line (broker connection, pool, consumer messages).
WORKER_LOG_FORMAT = "%(asctime)s %(levelname)s %(processName)s %(name)s %(message)s"

#: Marker the ``test_failure_logged`` e2e test greps for.
FAILURE_MARKER = "task_failure"

_START_TIMES: dict[str, float] = {}


def logger() -> logging.Logger:
    """Return the application logger."""
    return logging.getLogger(LOGGER_NAME)


def _resolve_level(level: str | int | None) -> str | int:
    """Normalise ``CELERY_LOG_LEVEL`` to something ``dictConfig`` accepts.

    Celery's worker bootstrap stores the numeric level in the environment
    (``"20"`` for INFO), which ``dictConfig`` rejects as an unknown *name*.
    """
    raw = level if level is not None else os.getenv("CELERY_LOG_LEVEL", "INFO")
    if isinstance(raw, int):
        return raw
    text = str(raw).strip().upper()
    if text.isdigit():
        return int(text)
    if text not in logging.getLevelNamesMapping():
        return "INFO"
    return text


def configure_logging(level: str | int | None = None) -> None:
    """Install the logging configuration (console handler + formats).

    Args:
        level: Log level name or number; defaults to ``CELERY_LOG_LEVEL``.
            Celery's own worker bootstrap rewrites ``CELERY_LOG_LEVEL`` to a
            number (``"20"``), so numeric values are accepted here.
    """
    resolved = _resolve_level(level)
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "worker": {"format": WORKER_LOG_FORMAT},
                "task": {"format": TASK_LOG_FORMAT},
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "worker",
                    "stream": "ext://sys.stdout",
                }
            },
            "loggers": {
                LOGGER_NAME: {
                    "handlers": ["console"],
                    "level": resolved,
                    "propagate": False,
                }
            },
        }
    )


def _request_id(kwargs: dict[str, Any]) -> str:
    request = kwargs.get("request")
    return str(getattr(request, "id", None) or kwargs.get("task_id") or "-")


def _task_name(kwargs: dict[str, Any]) -> str:
    task = kwargs.get("task")
    return str(getattr(task, "name", None) or kwargs.get("task_name") or "-")


def _correlation_id(kwargs: dict[str, Any]) -> str:
    request = kwargs.get("request")
    headers = getattr(request, "headers", None) or {}
    return str(headers.get("correlation_id", "-"))


def on_task_prerun(**kwargs: Any) -> None:
    """Record the start time and log the task id, name and correlation id."""
    task_id = _request_id(kwargs)
    _START_TIMES[task_id] = time.perf_counter()
    logger().info(
        "task_prerun task=%s id=%s correlation_id=%s",
        _task_name(kwargs),
        task_id,
        _correlation_id(kwargs),
    )


def on_task_postrun(**kwargs: Any) -> None:
    """Log the terminal state and the measured duration."""
    task_id = _request_id(kwargs)
    started = _START_TIMES.pop(task_id, None)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 3) if started else -1.0
    logger().info(
        "task_postrun task=%s id=%s state=%s elapsed_ms=%s",
        _task_name(kwargs),
        task_id,
        kwargs.get("state", "UNKNOWN"),
        elapsed_ms,
    )


def on_task_failure(**kwargs: Any) -> None:
    """Log a terminal failure with its exception type and message."""
    exception = kwargs.get("exception")
    logger().error(
        "%s task=%s id=%s error=%s: %s",
        FAILURE_MARKER,
        _task_name(kwargs),
        _request_id(kwargs),
        type(exception).__name__ if exception is not None else "Unknown",
        exception,
    )


def on_task_retry(**kwargs: Any) -> None:
    """Log a retry decision with the attempt count and the reason."""
    request = kwargs.get("request")
    logger().warning(
        "task_retry task=%s id=%s retries=%s reason=%s",
        _task_name(kwargs),
        _request_id(kwargs),
        getattr(request, "retries", "?"),
        kwargs.get("reason"),
    )


def install(celery_app=None) -> None:
    """Configure logging and connect the lifecycle handlers (idempotent).

    Args:
        celery_app: The Celery app whose ``worker_log_format`` /
            ``worker_task_log_format`` are set. Optional so the pure logging
            setup can be used by a script.
    """
    from celery.signals import (
        task_failure,
        task_postrun,
        task_prerun,
        task_retry,
    )

    configure_logging()

    for signal, handler in (
        (task_prerun, on_task_prerun),
        (task_postrun, on_task_postrun),
        (task_failure, on_task_failure),
        (task_retry, on_task_retry),
    ):
        # dispatch_uid keeps repeated install() calls from double-logging.
        signal.connect(handler, dispatch_uid=f"celery_app.{signal.name}")

    if celery_app is not None:
        celery_app.conf.worker_log_format = WORKER_LOG_FORMAT
        celery_app.conf.worker_task_log_format = TASK_LOG_FORMAT


__all__ = [
    "FAILURE_MARKER",
    "LOGGER_NAME",
    "TASK_LOG_FORMAT",
    "WORKER_LOG_FORMAT",
    "configure_logging",
    "install",
    "logger",
    "on_task_failure",
    "on_task_postrun",
    "on_task_prerun",
    "on_task_retry",
]
