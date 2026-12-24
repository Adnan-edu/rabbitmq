#!/usr/bin/env python3
"""Report RabbitMQ queue depth without consuming anything (5.4).

Uses a *passive* ``queue_declare``: the queue must already exist and is never
created or modified by monitoring. A missing queue closes the channel
(``ChannelClosedByBroker``), so every queue gets a fresh channel — that is
chapter bug E9, handled here instead of crashing the report.

Usage:
    python scripts/check_queues.py
    python scripts/check_queues.py --queues default high_priority dead_letter --json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Callable, Iterable

# Allow ``python scripts/check_queues.py`` without exporting PYTHONPATH.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, "src")))


def _connection_parameters():
    """Build pika parameters from ``CELERY_BROKER_URL``/``CELERY_TLS``/``RABBITMQ_*``."""
    from celery_app.pika_connection import connection_parameters

    return connection_parameters()


def _open_channel():
    """Return ``(connection, channel)``; the caller closes both."""
    import pika

    connection = pika.BlockingConnection(_connection_parameters())
    return connection, connection.channel()


def collect_queue_stats(
    queues: Iterable[str], channel_factory: Callable[[], Any] | None = None
) -> dict[str, dict[str, int | None]]:
    """Return ``{queue: {"messages", "consumers"}}``.

    AMQP 0-9-1 ``Queue.DeclareOk`` carries only ``queue``,
    ``message_count`` and ``consumer_count``: unacked delivery counts are not
    available from passive declare (use the Management API if needed).

    Args:
        queues: Queue names to inspect.
        channel_factory: Injectable factory returning a channel, or a
            ``(connection, channel)`` pair (used by unit tests).

    Returns:
        One entry per queue. A queue that does not exist (or any broker error)
        yields ``None`` values instead of raising, so one missing queue cannot
        blind the whole report.
    """
    factory = channel_factory or _open_channel
    stats: dict[str, dict[str, int | None]] = {}

    for name in queues:
        channel = factory()
        connection = None
        if isinstance(channel, tuple):
            connection, channel = channel
        try:
            declared = channel.queue_declare(queue=name, passive=True)
            method = declared.method
            stats[name] = {
                "messages": int(getattr(method, "message_count", 0) or 0),
                "consumers": int(getattr(method, "consumer_count", 0) or 0),
            }
        except Exception:
            stats[name] = {"messages": None, "consumers": None}
        finally:
            try:
                channel.close()
            except Exception:  # pragma: no cover - broker already closed it
                pass
            if connection is not None:
                try:
                    connection.close()
                except Exception:  # pragma: no cover
                    pass

    return stats


def queue_depth(
    queue: str, channel_factory: Callable[[], Any] | None = None
) -> int | None:
    """Return the ready-message count for ``queue``, or ``None`` if absent."""
    return collect_queue_stats((queue,), channel_factory=channel_factory)[queue][
        "messages"
    ]


def default_queues() -> list[str]:
    """Declared queue names from the single source of truth (``routing.py``)."""
    from celery_app.routing import CELERY_QUEUES

    return [queue.name for queue in CELERY_QUEUES]


def main(argv: list[str] | None = None) -> int:
    """Print the queue report; exit 1 only if the broker is unreachable."""
    parser = argparse.ArgumentParser(description="Report RabbitMQ queue depth.")
    parser.add_argument(
        "--queues", nargs="+", help="queue names (default: every declared lane)"
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)

    names = args.queues or default_queues()

    try:
        stats = collect_queue_stats(names)
    except Exception as exc:  # broker unreachable
        print(f"error: cannot reach the broker: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(stats, indent=2))
        return 0

    print(f"{'queue':<16}{'messages':>10}{'consumers':>11}")
    for name, row in stats.items():
        messages = "-" if row["messages"] is None else row["messages"]
        consumers = "-" if row["consumers"] is None else row["consumers"]
        note = "  (missing)" if row["messages"] is None else ""
        print(f"{name:<16}{messages:>10}{consumers:>11}{note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
