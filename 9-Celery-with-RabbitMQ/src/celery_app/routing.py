"""Single source of truth for exchanges, queues and task routes.

Producers, consumers, Beat and the tests all import the declarations from
here. Declaring a queue with different arguments in two places is the most
common Celery-on-RabbitMQ production incident (``PRECONDITION_FAILED``
closes the channel), so nothing else is allowed to build a ``Queue``.

Topology (PLANS.md §4)::

    exchange celery (direct)          exchange celery.dlx (direct)
    ├─ default        task.default    └─ dead_letter  task.dead
    ├─ high_priority  task.high          (terminal)
    ├─ low_priority   task.low
    ├─ io             task.io
    └─ cpu            task.cpu
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from kombu import Exchange, Queue

#: Primary exchange. All work lanes are bound to it with a routing key.
EXCHANGE_NAME = "celery"

#: Exchange used for terminal failures.
DEAD_LETTER_EXCHANGE_NAME = "celery.dlx"

#: Default route for tasks with no explicit mapping.
DEFAULT_QUEUE = "default"

#: Priority bounds. RabbitMQ allows 0-255; the chapter uses 10 (5.5).
MAX_PRIORITY = 10
DEFAULT_PRIORITY = 5

#: Priorities used by the demo tasks (higher number = more urgent on RabbitMQ).
CRITICAL_PRIORITY = 9
BULK_PRIORITY = 1

#: Queue names, referenced by the lane table and the scripts.
DEFAULT_QUEUE_NAME = "default"
HIGH_PRIORITY_QUEUE = "high_priority"
LOW_PRIORITY_QUEUE = "low_priority"
IO_QUEUE = "io"
CPU_QUEUE = "cpu"
DEAD_LETTER_QUEUE = "dead_letter"


def work_exchange() -> Exchange:
    """Return the direct exchange every work lane is bound to."""
    return Exchange(EXCHANGE_NAME, type="direct", durable=True)


def dead_letter_exchange() -> Exchange:
    """Return the direct exchange terminal failures are published to."""
    return Exchange(DEAD_LETTER_EXCHANGE_NAME, type="direct", durable=True)


def queue_type() -> str:
    """Return the broker queue type: ``classic`` (default) or ``quorum``.

    Defined here, not in ``config.py``, so ``routing.py`` stays import-free:
    ``config`` imports ``routing`` (for ``task_queues``), never the reverse.
    ``config.queue_type`` re-exports this function.
    """
    return os.getenv("QUEUE_TYPE", "classic").strip().lower() or "classic"


def _dead_letter_arguments() -> dict:
    """The DLX argument pair every work queue carries (5.6).

    One builder, used by every queue: a queue that dead-letters to a slightly
    different name is a silent message leak.
    """
    return {
        "x-dead-letter-exchange": DEAD_LETTER_EXCHANGE_NAME,
        "x-dead-letter-routing-key": "task.dead",
    }


def _base_arguments() -> dict:
    """Arguments every work queue carries: queue type + dead-letter target."""
    arguments = {"x-queue-type": queue_type()}
    arguments.update(_dead_letter_arguments())
    return arguments


def _queue(name: str, routing_key: str, **extra_arguments) -> Queue:
    """Build a durable queue bound to the work exchange."""
    arguments = _base_arguments()
    arguments.update(extra_arguments)
    return Queue(
        name,
        work_exchange(),
        routing_key=routing_key,
        durable=True,
        queue_arguments=arguments,
    )


#: Declared queues. Imported by ``config.py`` (``task_queues``).
CELERY_QUEUES: list[Queue] = [
    _queue(DEFAULT_QUEUE_NAME, "task.default"),
    _queue(HIGH_PRIORITY_QUEUE, "task.high", **{"x-max-priority": MAX_PRIORITY}),
    _queue(LOW_PRIORITY_QUEUE, "task.low", **{"x-max-priority": MAX_PRIORITY}),
    # Bounded lane (5.10): a runaway producer is rejected instead of growing
    # the queue until the broker runs out of memory/disk.
    # ``x-overflow`` values for classic queues are ``drop-head`` and
    # ``reject-publish``; ``reject-publish-dlq`` is quorum-queue only, so the
    # rejection is surfaced to the producer through publisher confirms
    # (``broker_transport_options``) instead.
    _queue(
        IO_QUEUE,
        "task.io",
        **{"x-max-length": 10000, "x-overflow": "reject-publish"},
    ),
    _queue(CPU_QUEUE, "task.cpu"),
    # Terminal lane: no DLX, nothing dead-letters a dead letter.
    Queue(
        DEAD_LETTER_QUEUE,
        dead_letter_exchange(),
        routing_key="task.dead",
        durable=True,
        queue_arguments={"x-queue-type": queue_type()},
    ),
]

#: Task name -> routing options. Imported by ``config.py`` (``task_routes``).
CELERY_ROUTES: dict[str, dict] = {
    "celery_app.tasks.priority.critical_task": {
        "queue": HIGH_PRIORITY_QUEUE,
        "priority": CRITICAL_PRIORITY,
    },
    "celery_app.tasks.priority.normal_task": {
        "queue": DEFAULT_QUEUE,
        "priority": DEFAULT_PRIORITY,
    },
    "celery_app.tasks.priority.bulk_task": {
        "queue": LOW_PRIORITY_QUEUE,
        "priority": BULK_PRIORITY,
    },
    "celery_app.tasks.io.send_email": {"queue": IO_QUEUE},
    "celery_app.tasks.io.process_image": {"queue": IO_QUEUE},
    "celery_app.tasks.data.transform_data": {"queue": CPU_QUEUE},
    "celery_app.tasks.data.aggregate": {"queue": CPU_QUEUE},
}


#: Worker recycling bound (5.5, 5.8): bounds memory growth in long-lived pools.
MAX_TASKS_PER_CHILD = 100


@dataclass(frozen=True)
class Lane:
    """One worker process: the queues it consumes and how it is tuned.

    A Celery worker has a single prefetch multiplier and a single pool, so a
    lane is one *process*. Sharing values across queues would silently make
    priorities and long tasks compete for the same prefetched slots.
    """

    name: str
    queues: tuple[str, ...]
    concurrency: int
    prefetch: int
    pool: str = "prefork"

    @property
    def queue_argument(self) -> str:
        """The ``-Q`` value for this lane."""
        return ",".join(self.queues)


#: Worker profiles. ``start_workers.sh`` reads the same table via
#: ``python -m celery_app.lanes``, so shell and Python cannot drift (5.8).
LANES: dict[str, Lane] = {
    "high": Lane("high", (HIGH_PRIORITY_QUEUE,), concurrency=5, prefetch=1),
    "default_io": Lane(
        "default_io", (DEFAULT_QUEUE_NAME, IO_QUEUE), concurrency=4, prefetch=2
    ),
    "cpu": Lane("cpu", (CPU_QUEUE,), concurrency=2, prefetch=1),
    "low": Lane("low", (LOW_PRIORITY_QUEUE,), concurrency=2, prefetch=2),
}



def queue_for(task_name: str) -> str:
    """Return the lane a task name is routed to (exact match, then default)."""
    route = CELERY_ROUTES.get(task_name, {})
    return route.get("queue", DEFAULT_QUEUE)


def priority_for(task_name: str, default: int = DEFAULT_PRIORITY) -> int:
    """Return the default publish priority for a task name."""
    return CELERY_ROUTES.get(task_name, {}).get("priority", default)


def queue_names() -> list[str]:
    """Return every declared queue name, in declaration order."""
    return [queue.name for queue in CELERY_QUEUES]


def work_queue_names() -> list[str]:
    """Return the lanes a *worker* should consume.

    ``dead_letter`` is deliberately excluded: a worker that consumes it will
    re-execute poison messages and dead-letter them again, forever. The
    dead-letter lane is drained by ``scripts/replay_dead_letter.py`` (or a
    dedicated ``dead@host`` inspector), never by a normal worker.
    """
    return [name for name in queue_names() if name != DEAD_LETTER_QUEUE]


__all__ = [
    "BULK_PRIORITY",
    "CELERY_QUEUES",
    "CELERY_ROUTES",
    "CPU_QUEUE",
    "CRITICAL_PRIORITY",
    "DEAD_LETTER_EXCHANGE_NAME",
    "DEAD_LETTER_QUEUE",
    "DEFAULT_PRIORITY",
    "DEFAULT_QUEUE",
    "DEFAULT_QUEUE_NAME",
    "EXCHANGE_NAME",
    "HIGH_PRIORITY_QUEUE",
    "IO_QUEUE",
    "LANES",
    "Lane",
    "LOW_PRIORITY_QUEUE",
    "MAX_PRIORITY",
    "MAX_TASKS_PER_CHILD",
    "dead_letter_exchange",
    "priority_for",
    "queue_for",
    "queue_names",
    "work_exchange",
    "work_queue_names",
]

