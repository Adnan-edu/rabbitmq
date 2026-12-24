"""End-to-end tests for the Celery application.

These tests send tasks through RabbitMQ and require:

* A running RabbitMQ broker on ``localhost:5672`` (default guest/guest).
* A running Redis on ``localhost:6379`` (result backend).
* Celery workers consuming the lanes declared in ``celery_app.routing``.

``scripts/run_e2e.sh`` starts the whole stack; to run a single test manually:

    docker compose up -d
    ./scripts/start_workers.sh &
    python -m pytest tests/test_e2e.py -m e2e
"""

import pytest

from tests.helpers import wait_for_result

pytestmark = pytest.mark.e2e


def test_add_e2e(broker_app):
    """Send ``add`` through RabbitMQ and verify the result comes back."""
    from celery_app.tasks.math import add

    result = add.delay(21, 21)
    wait_for_result(result, timeout=30)

    assert result.result == 42, f"Expected 42, got {result.result}"


def test_add_e2e_negative(broker_app):
    """Send ``add`` with negative numbers through RabbitMQ."""
    from celery_app.tasks.math import add

    result = add.delay(-10, 5)
    wait_for_result(result, timeout=30)

    assert result.result == -5, f"Expected -5, got {result.result}"


def test_echo(broker_app):
    """A JSON payload survives publish -> broker -> worker -> backend (5.1)."""
    from tests.helpers import TaskTimeout

    payload = {
        "text": "hello",
        "int": 7,
        "float": 1.5,
        "bool": True,
        "none": None,
        "list": [1, 2, 3],
        "nested": {"k": ["v", 0]},
    }

    # Publish by name: the producer never imports worker code.
    async_result = broker_app.send_task(
        "celery_app.tasks.system.echo", args=[payload]
    )

    try:
        wait_for_result(async_result, timeout=25)
    except TaskTimeout:
        pytest.fail(
            "echo never completed through the broker "
            f"(state={async_result.state}); is a worker consuming the queue?"
        )

    assert async_result.result == payload


def test_progress(broker_app):
    """``AsyncResult.info`` exposes ``PROGRESS`` meta while the task runs (5.4)."""
    from tests.helpers import TaskTimeout, wait_for_states

    async_result = broker_app.send_task(
        "celery_app.tasks.system.progress_task", args=[4, 0.4]
    )

    try:
        seen = wait_for_states(async_result, {"PROGRESS"}, timeout=25)
        wait_for_result(async_result, timeout=25)
    except TaskTimeout:
        pytest.fail(
            "progress_task never published PROGRESS "
            f"(saw {seen if 'seen' in locals() else []}, final={async_result.state})"
        )

    assert "PROGRESS" in seen
    assert async_result.result == {"current": 4, "total": 4}


def test_failure_logged(broker_app):
    """A failure leaves a structured entry in the worker log (5.4)."""
    import pathlib
    import time

    from tests.helpers import WORKER_LOG

    log_path = pathlib.Path(WORKER_LOG)
    if not log_path.exists():
        pytest.fail(f"worker log {log_path} not found; start the worker with start_worker.sh")

    async_result = broker_app.send_task(
        "celery_app.tasks.math.divide", args=[1, 0]
    )
    wait_for_result(async_result, timeout=25)

    assert async_result.state == "FAILURE"

    # The handler logs asynchronously; poll the file instead of sleeping blindly.
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        text = log_path.read_text(errors="replace")
        if "task_failure" in text and "celery_app.tasks.math.divide" in text:
            break
        time.sleep(0.2)

    assert "task_failure" in text, "no structured task_failure entry in the worker log"
    assert "celery_app.tasks.math.divide" in text


def test_priority_order(broker_app):
    """Higher priority tasks are delivered first inside one queue (5.5).

    A throw-away queue is declared with the *same* ``x-max-priority`` argument
    the real lanes use, and the tasks are published by Celery with explicit
    exchange/routing key so the test is deterministic: no worker can race it
    for the messages, and the assertion is about broker delivery order rather
    than wall-clock timing.

    The Celery-side lane mapping (``critical_task -> high_priority``) is proven
    by ``tests/test_routing.py``.
    """
    import json
    import uuid

    import pika

    from tests.helpers import connection_parameters

    name = f"priority_probe_{uuid.uuid4().hex[:8]}"
    arguments = {"x-max-priority": 10}
    connection = pika.BlockingConnection(connection_parameters())
    channel = connection.channel()
    channel.queue_declare(queue=name, durable=True, arguments=arguments)

    # Register the probe lane with the app so Celery declares it identically
    # (declaration mismatch would raise PRECONDITION_FAILED and close the
    # channel - the exact production incident PLANS.md §4 warns about).
    from kombu import Exchange, Queue

    broker_app.amqp.queues[name] = Queue(
        name,
        Exchange("", type="direct"),
        routing_key=name,
        durable=True,
        queue_arguments=arguments,
    )

    try:
        plan = [
            ("bulk", "bulk-1", 1),
            ("bulk", "bulk-2", 1),
            ("bulk", "bulk-3", 1),
            ("critical", "critical-1", 9),
            ("critical", "critical-2", 9),
        ]
        for task, label, priority in plan:
            broker_app.send_task(
                f"celery_app.tasks.priority.{task}_task",
                kwargs={"label": label},
                queue=name,
                priority=priority,
            )

        observed = []
        while True:
            frame, properties, body = channel.basic_get(queue=name, auto_ack=True)
            if frame is None:
                break
            # Celery protocol v2: AMQP headers carry the task name; the body is
            # [args, kwargs, embed], so kwargs["label"] identifies the message.
            _, kwargs, _ = json.loads(body)
            task_name = properties.headers["task"]
            observed.append((task_name, kwargs["label"], properties.priority))

        labels = [label for _, label, _ in observed]
        assert labels == [
            "critical-1",
            "critical-2",
            "bulk-1",
            "bulk-2",
            "bulk-3",
        ], f"observed: {observed}"
        assert [priority for _, _, priority in observed] == [9, 9, 1, 1, 1]
        assert all(task.startswith("celery_app.tasks.priority.") for task, _, _ in observed)
    finally:
        channel.queue_delete(queue=name)
        connection.close()



def test_queue_depth():
    """``queue_depth`` reads a live queue's depth without consuming (5.4)."""
    import uuid

    import pika

    from scripts.check_queues import queue_depth
    from tests.helpers import connection_parameters

    name = f"probe_{uuid.uuid4().hex[:8]}"
    connection = pika.BlockingConnection(connection_parameters())
    channel = connection.channel()
    # Durable (not transient) so RabbitMQ 4 accepts it, and *not* exclusive:
    # ``queue_depth`` inspects it over a second connection.
    channel.queue_declare(queue=name, durable=True)

    try:
        for index in range(3):
            channel.basic_publish(exchange="", routing_key=name, body=str(index))

        assert queue_depth(name) == 3
        assert queue_depth(f"{name}_missing") is None
    finally:
        channel.queue_delete(queue=name)
        connection.close()


def test_retry_then_success(broker_app):
    """A task that fails twice and then succeeds reports SUCCESS, 3 attempts (5.6)."""
    import uuid

    async_result = broker_app.send_task(
        "celery_app.tasks.system.fail_then_succeed",
        kwargs={"key": uuid.uuid4().hex, "fail_times": 2},
    )
    wait_for_result(async_result, timeout=60)

    assert async_result.state == "SUCCESS"
    assert async_result.result["attempts"] == 3


def test_dead_letter(broker_app):
    """A permanently failing task is nacked and dead-lettered, not requeued (5.6)."""
    import time

    from tests.helpers import queue_depth, purge_queues

    purge_queues(("dead_letter",))

    async_result = broker_app.send_task("celery_app.tasks.system.always_fails")
    wait_for_result(async_result, timeout=30)
    assert async_result.state == "FAILURE"

    # The rejection and the dead-letter copy are broker-asynchronous.
    deadline = time.monotonic() + 15
    depth = 0
    while time.monotonic() < deadline:
        depth = queue_depth("dead_letter") or 0
        if depth > 0:
            break
        time.sleep(0.2)

    assert depth > 0, "always_fails was acked instead of dead-lettered (no DLX/nack)"


def test_dead_letter_replay(broker_app):
    """A real Celery v2 dead letter is replayed with its header and properties (5.6)."""
    import json
    import time

    import pika

    from scripts.replay_dead_letter import replay
    from tests.helpers import connection_parameters, purge_queues, queue_depth

    # An empty dead-letter lane: a stale message from an earlier test must not
    # be the one that gets replayed. Lanes are declared by routing.py/topology
    # (never by this test), so QUEUE_TYPE=classic|quorum is respected.
    purge_queues(("dead_letter",))

    # Produce a genuine Celery protocol v2 message and let a live worker fail
    # it permanently, so RabbitMQ dead-letters it with x-death metadata.
    async_result = broker_app.send_task("celery_app.tasks.system.always_fails")
    wait_for_result(async_result, timeout=30)
    assert async_result.state == "FAILURE"

    deadline = time.monotonic() + 15
    depth = 0
    while time.monotonic() < deadline:
        depth = queue_depth("dead_letter") or 0
        if depth >= 1:
            break
        time.sleep(0.2)
    assert depth >= 1, "always_fails was not dead-lettered"

    # Peek at the genuine dead letter, then requeue it untouched for replay().
    connection = pika.BlockingConnection(connection_parameters())
    channel = connection.channel()
    try:
        frame, original_properties, original_body = channel.basic_get(
            queue="dead_letter", auto_ack=False
        )
        assert frame is not None
        channel.basic_nack(delivery_tag=frame.delivery_tag, requeue=True)
    finally:
        channel.close()
        connection.close()

    original_headers = dict(original_properties.headers or {})
    assert original_headers["task"] == "celery_app.tasks.system.always_fails"
    assert original_headers["id"] == async_result.id
    assert original_headers.get("x-first-death-queue") == "default"
    deaths = original_headers.get("x-death")
    assert isinstance(deaths, list) and deaths
    assert deaths[0]["queue"] == "default"
    assert original_properties.content_encoding == "utf-8"
    assert original_properties.correlation_id == async_result.id
    assert original_properties.priority is not None
    original_priority = original_properties.priority
    original_payload = json.loads(original_body)
    assert isinstance(original_payload, list) and len(original_payload) == 3

    # No target_queue: replay follows x-first-death-queue back to default.
    report = replay(limit=1)

    assert report["replayed"] == 1
    assert report["tasks"] == ["celery_app.tasks.system.always_fails"]
    assert report["targets"] == ["default"]

    # The default worker consumes the replay and fails it again; RabbitMQ
    # dead-letters the new copy, which must keep its AMQP properties and carry
    # the incremented retry counter.
    deadline = time.monotonic() + 15
    depth = 0
    while time.monotonic() < deadline:
        depth = queue_depth("dead_letter") or 0
        if depth >= 1:
            break
        time.sleep(0.2)
    assert depth >= 1, "replayed task did not return to dead_letter"

    connection = pika.BlockingConnection(connection_parameters())
    channel = connection.channel()
    try:
        frame, replayed_properties, replayed_body = channel.basic_get(
            queue="dead_letter", auto_ack=False
        )
        assert frame is not None
        channel.basic_nack(delivery_tag=frame.delivery_tag, requeue=False)
    finally:
        channel.close()
        connection.close()

    replayed_headers = dict(replayed_properties.headers or {})
    assert replayed_headers["task"] == "celery_app.tasks.system.always_fails"
    assert replayed_headers["id"] == async_result.id
    assert replayed_headers["retries"] == int(
        original_headers.get("retries", 0) or 0
    ) + 1
    assert replayed_properties.content_encoding == original_properties.content_encoding
    assert replayed_properties.correlation_id == original_properties.correlation_id
    assert replayed_properties.priority == original_priority
    replayed_payload = json.loads(replayed_body)
    assert isinstance(replayed_payload, list) and len(replayed_payload) == 3

    purge_queues(("dead_letter",))


def test_countdown_expiry(broker_app):
    """An expired task is dropped by the broker instead of running late (5.2, 5.6)."""
    import time

    label = f"expired-{time.time_ns()}"
    async_result = broker_app.send_task(
        "celery_app.tasks.system.stale_task",
        args=[label],
        countdown=5,
        expires=1,
    )

    # Wait longer than both the countdown and the TTL: a late execution would
    # have produced SUCCESS (and a STALE_KEY entry) by now.
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if async_result.ready():
            break
        time.sleep(0.5)

    # Celery 5.7 marks an expired message REVOKED (the broker/worker dropped it
    # before it could run); other paths leave it PENDING. Either way it must
    # not have executed.
    assert async_result.state in {"REVOKED", "PENDING"}, (
        f"expired task still executed (state={async_result.state}); "
        "the message outlived its TTL"
    )

    from celery_app.tasks.system import STALE_KEY
    from tests.helpers import redis_client

    executed = [
        item.decode() if isinstance(item, bytes) else item
        for item in redis_client().lrange(STALE_KEY, 0, -1)
    ]
    assert label not in executed

def test_started_state(broker_app):
    """``STARTED`` is observable while a task runs (5.4, 5.7)."""
    from tests.helpers import TaskTimeout, wait_for_states

    # Under the per-task soft limit (2s) but slow enough to be observed.
    async_result = broker_app.send_task(
        "celery_app.tasks.system.slow_task", args=[1.5]
    )

    try:
        seen = wait_for_states(async_result, {"STARTED"}, timeout=25)
    except TaskTimeout:
        pytest.fail(
            "STARTED was never observed "
            f"(saw {async_result.state}); is task_track_started enabled?"
        )

    wait_for_result(async_result, timeout=30)

    assert "STARTED" in seen


def test_chord(broker_app):
    """A chord callback receives every group result (5.7)."""
    from celery import chord

    from celery_app.tasks.math import add
    from celery_app.tasks.workflows import summarize

    header = [add.s(1, 1), add.s(2, 2), add.s(3, 3)]
    async_result = chord(header)(summarize.s())

    wait_for_result(async_result, timeout=60)

    assert async_result.result == {"sum": 12, "count": 3}

def test_burst_all_succeed_once(broker_app):
    """A burst across the ``io`` and ``cpu`` lanes completes exactly once (5.8)."""
    from celery_app.core.counters import execution_count

    async_results = []
    for index in range(10):
        async_results.append(
            broker_app.send_task(
                "celery_app.tasks.io.process_image",
                kwargs={"path": f"burst-{index}.png", "width": 320},
            )
        )
        async_results.append(
            broker_app.send_task(
                "celery_app.tasks.data.aggregate",
                args=[[{"id": index, "value": index}]],
            )
        )

    for async_result in async_results:
        wait_for_result(async_result, timeout=90)

    states = [async_result.state for async_result in async_results]
    assert states == ["SUCCESS"] * len(async_results), f"states: {states}"

    counts = [execution_count(async_result.id) for async_result in async_results]
    assert counts == [1] * len(async_results), f"duplicate executions: {counts}"


@pytest.mark.slow
def test_soft_time_limit(broker_app):
    """``slow_task`` is stopped by its soft time limit instead of running on (5.8)."""
    from celery_app import client

    async_result = broker_app.send_task(
        "celery_app.tasks.system.slow_task", args=[10]
    )
    wait_for_result(async_result, timeout=40)

    status = client.status(async_result.id, app=broker_app)

    assert status["state"] == "FAILURE"
    assert "TimeLimit" in (status["error"] or ""), f"unexpected error: {status['error']}"

def test_periodic_retry(broker_app):
    """A failing periodic task is retried instead of waiting for tomorrow (5.9)."""
    import uuid

    slot = f"retry-{uuid.uuid4().hex[:8]}"
    async_result = broker_app.send_task(
        "celery_app.tasks.periodic.cleanup",
        kwargs={"bucket": "tmp", "slot": slot, "fail_times": 1},
    )

    wait_for_result(async_result, timeout=60)

    assert async_result.state == "SUCCESS"
    assert async_result.result["attempts"] == 2


@pytest.mark.slow
def test_beat_fires():
    """Beat publishes the scheduled task repeatedly (5.9).

    The default schedule is deliberately slow (30s heartbeat, 15m cleanup), so
    this test injects a 2-second entry through ``CELERY_BEAT_TEST=1`` and runs
    its *own* Beat process with its own schedule file.
    """
    import os
    import subprocess
    import sys
    import tempfile
    import time

    from celery_app.core.counters import EXECUTION_KEY, execution_count
    from tests.helpers import PROJECT_ROOT, redis_client

    # Start from zero so the assertion is about *this* Beat process.
    redis_client().delete(EXECUTION_KEY.format(task_id="heartbeat"))

    env = {
        **os.environ,
        "PYTHONPATH": str(PROJECT_ROOT / "src"),
        "CELERY_BEAT_TEST": "1",
    }
    schedule_file = tempfile.mktemp(prefix="celerybeat-test-")

    beat = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "celery",
            "-A",
            "celery_app.app",
            "beat",
            "--loglevel=warning",
            f"--schedule={schedule_file}",
            "--pidfile=",
        ],
        cwd=str(PROJECT_ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        deadline = time.monotonic() + 25
        observed = 0
        while time.monotonic() < deadline:
            observed = execution_count("heartbeat")
            if observed >= 2:
                break
            time.sleep(0.5)
    finally:
        beat.terminate()
        try:
            beat.wait(timeout=10)
        except subprocess.TimeoutExpired:  # pragma: no cover
            beat.kill()
        for suffix in ("", ".db", ".dat", ".bak"):
            try:
                os.unlink(schedule_file + suffix)
            except OSError:
                pass

    assert observed >= 2, f"Beat fired {observed} time(s); expected at least 2"

def test_queues_empty_after_full_run(broker_app):
    """Every *consumed* work lane drains to zero after its work is processed."""
    import time

    from celery_app.routing import work_queue_names
    from scripts.check_queues import collect_queue_stats
    from tests.helpers import queue_depth

    candidates = {
        "default": ("celery_app.tasks.system.echo", ("drained",)),
        "high_priority": ("celery_app.tasks.priority.critical_task", ()),
        "low_priority": ("celery_app.tasks.priority.bulk_task", ()),
        "io": ("celery_app.tasks.io.send_email", ("a@example.com", "s", "b")),
        "cpu": ("celery_app.tasks.data.aggregate", ([{"id": 1, "value": 2}],)),
    }

    # Only lanes with a live consumer can drain. Tier "fast" runs default+io only,
    # tier "full" runs every lane; the test is valid in both.
    stats = collect_queue_stats(work_queue_names())
    consumed = {lane: value for lane, value in candidates.items() if stats[lane]["consumers"]}
    assert consumed, "no worker is consuming any lane; start the workers first"

    async_results = []
    for lane, (task, args) in consumed.items():
        async_results.append(broker_app.send_task(task, args=list(args), queue=lane))

    for async_result in async_results:
        wait_for_result(async_result, timeout=60)

    deadline = time.monotonic() + 20
    depths = {}
    while time.monotonic() < deadline:
        depths = {lane: queue_depth(lane) for lane in consumed}
        if all(value == 0 for value in depths.values()):
            break
        time.sleep(0.5)

    assert all(value == 0 for value in depths.values()), f"lanes not drained: {depths}"



def test_dead_letter_only_holds_intentional_failures(broker_app):
    """The dead-letter lane contains exactly the failure we injected (DoD 13)."""
    import time

    import pika

    from tests.helpers import connection_parameters, purge_queues, queue_depth

    purge_queues(("dead_letter",))

    async_result = broker_app.send_task("celery_app.tasks.system.always_fails")
    wait_for_result(async_result, timeout=30)

    deadline = time.monotonic() + 15
    depth = 0
    while time.monotonic() < deadline:
        depth = queue_depth("dead_letter") or 0
        if depth >= 1:
            break
        time.sleep(0.2)

    assert depth == 1, f"expected exactly 1 dead letter, found {depth}"

    connection = pika.BlockingConnection(connection_parameters())
    channel = connection.channel()
    try:
        frame, properties, _ = channel.basic_get(queue="dead_letter", auto_ack=False)
        assert frame is not None
        # Leave the lane as we found it (empty) and keep the proof in the assert.
        channel.basic_nack(delivery_tag=frame.delivery_tag, requeue=False)
    finally:
        channel.close()
        connection.close()

    assert (properties.headers or {}).get("task") == "celery_app.tasks.system.always_fails"

    purge_queues(("dead_letter",))


