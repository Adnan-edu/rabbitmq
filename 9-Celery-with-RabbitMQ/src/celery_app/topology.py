"""Declare the full RabbitMQ topology, independent of who consumes what.

A Celery worker only declares and binds the queues *it* consumes. The
``dead_letter`` lane is deliberately never consumed by a worker, so without an
explicit declaration its binding to ``celery.dlx`` is never created — and
RabbitMQ silently drops dead letters published to an unbound routing key.

Every script that starts the system calls :func:`declare_topology`, which is
idempotent (declaring an identical exchange/queue/binding is a no-op).

Usage:
    python -m celery_app.topology
"""

from __future__ import annotations

from celery_app.routing import (
    CELERY_QUEUES,
    dead_letter_exchange,
    queue_names,
    work_exchange,
)


def declare_topology(connection=None) -> list[str]:
    """Create the exchanges, queues and bindings from ``routing.py``.

    Args:
        connection: Optional ``kombu.Connection``; a new one is opened and
            closed when omitted.

    Returns:
        The queue names that were declared.

    Raises:
        kombu.exceptions.OperationalError: If the broker is unreachable, or if
            an existing queue has different arguments (``PRECONDITION_FAILED``
            — delete the queue and re-declare; a queue's arguments cannot be
            changed in place).
    """
    from kombu import Connection

    from celery_app.config import broker_url

    def _declare(conn) -> list[str]:
        channel = conn.default_channel
        for exchange in (work_exchange(), dead_letter_exchange()):
            exchange(channel).declare()
        for queue in CELERY_QUEUES:
            bound = queue(channel)
            bound.declare()
            bound.bind(channel)
        return queue_names()

    if connection is not None:
        return _declare(connection)

    with Connection(broker_url) as conn:
        return _declare(conn)


def main() -> int:
    """Declare the topology and print what exists."""
    names = declare_topology()
    print(f"declared {len(names)} queues: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
