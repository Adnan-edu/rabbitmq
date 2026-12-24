"""Unit tests for the routing table and priority lanes (5.5).

Routing lives in exactly one module (``celery_app.routing``). Producers,
workers, Beat and these tests all read the same declarations, which is what
prevents ``PRECONDITION_FAILED`` from a queue declared twice with different
arguments.
"""

import pytest

pytestmark = pytest.mark.unit

CRITICAL = "celery_app.tasks.priority.critical_task"
NORMAL = "celery_app.tasks.priority.normal_task"
BULK = "celery_app.tasks.priority.bulk_task"


def _queues_by_name() -> dict:
    from celery_app.routing import CELERY_QUEUES

    return {queue.name: queue for queue in CELERY_QUEUES}


def test_critical_task_routes_to_high_priority():
    """Urgent work goes to its own lane (5.5)."""
    from celery_app.routing import queue_for

    assert queue_for(CRITICAL) == "high_priority"


def test_priority_tasks_route_to_expected_lanes():
    """Normal work stays on ``default``; bulk work goes to ``low_priority``."""
    from celery_app.routing import queue_for

    assert queue_for(NORMAL) == "default"
    assert queue_for(BULK) == "low_priority"


def test_task_route_carries_a_default_priority():
    """Each priority lane has a sensible default priority, not 0."""
    from celery_app.routing import CELERY_ROUTES

    assert CELERY_ROUTES[CRITICAL]["priority"] > CELERY_ROUTES[BULK]["priority"] > 0


def test_priority_queue_declares_x_max_priority():
    """Priority is a *queue* argument; without it RabbitMQ ignores priority."""
    from celery_app.routing import MAX_PRIORITY

    queues = _queues_by_name()

    assert queues["high_priority"].queue_arguments["x-max-priority"] == MAX_PRIORITY
    assert queues["low_priority"].queue_arguments["x-max-priority"] == MAX_PRIORITY
    assert "x-max-priority" not in queues["default"].queue_arguments


def test_every_registered_task_has_a_lane():
    """Every task we ship is routable to a declared queue."""
    from celery_app.app import app
    from celery_app.routing import CELERY_QUEUES, queue_for

    # The worker imports the ``include`` modules at startup; do the same here
    # so the registry is populated in-process.
    app.loader.import_default_modules()

    declared = {queue.name for queue in CELERY_QUEUES}
    our_tasks = [name for name in app.tasks if name.startswith("celery_app.")]

    assert our_tasks, "no tasks registered; the include list is wrong"
    for task_name in our_tasks:
        assert queue_for(task_name) in declared, f"{task_name} has no declared lane"


def test_unknown_task_falls_back_to_default_lane():
    """An unrouted task uses ``default`` instead of crashing."""
    from celery_app.routing import queue_for

    assert queue_for("celery_app.does.not.exist") == "default"


def test_record_entry_appends_to_a_redis_list():
    """Priority tasks record ``(name, priority)`` so ordering is observable."""
    from celery_app.tasks.priority import ENTRY_KEY, record_entry

    class _FakeRedis:
        def __init__(self) -> None:
            self.lists: dict[str, list] = {}
            self.expiries: dict[str, int] = {}

        def rpush(self, key, value):
            self.lists.setdefault(key, []).append(value)

        def expire(self, key, ttl):
            self.expiries[key] = ttl

    fake = _FakeRedis()

    record_entry("critical-1", 9, client=fake)
    record_entry("bulk-1", 1, client=fake)

    assert fake.lists[ENTRY_KEY] == ["critical-1:9", "bulk-1:1"]
    assert fake.expiries[ENTRY_KEY] > 0  # the demo list must not live forever


def test_all_work_queues_declare_dlx():
    """Every work queue dead-letters to ``celery.dlx`` (5.6)."""
    from celery_app.routing import (
        CELERY_QUEUES,
        DEAD_LETTER_EXCHANGE_NAME,
        DEAD_LETTER_QUEUE,
    )

    for queue in CELERY_QUEUES:
        if queue.name == DEAD_LETTER_QUEUE:
            # The terminal lane must not dead-letter to itself.
            assert "x-dead-letter-exchange" not in queue.queue_arguments
            continue
        arguments = queue.queue_arguments
        assert arguments["x-dead-letter-exchange"] == DEAD_LETTER_EXCHANGE_NAME, queue.name
        assert arguments["x-dead-letter-routing-key"] == "task.dead", queue.name


def test_io_queue_is_bounded():
    """The io lane has a length cap that rejects overload (5.10, DoS guard).

    ``reject-publish-dlq`` (the value the plan first suggested) is only valid
    for quorum queues; on classic queues the choices are ``drop-head`` and
    ``reject-publish``. The producer learns about the rejection through
    publisher confirms, which is why ``broker_transport_options`` sets
    ``confirm_publish``.
    """
    from celery_app.routing import CELERY_QUEUES, IO_QUEUE

    queues = {queue.name: queue for queue in CELERY_QUEUES}
    arguments = queues[IO_QUEUE].queue_arguments

    assert arguments["x-max-length"] == 10000
    assert arguments["x-overflow"] == "reject-publish"



