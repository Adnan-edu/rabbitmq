"""Unit tests for the producer-side client (5.1, 5.2, 5.7).

The client publishes by *task name* (``app.send_task``) so a producer never
has to import — and therefore never accidentally runs — worker code.
"""

from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.unit


class _FakeApp:
    """Minimal stand-in for ``Celery`` exposing only what the client uses."""

    def __init__(self, task_id: str = "task-1", result=None) -> None:
        self.task_id = task_id
        self._result = result
        self.sent: list[dict] = []
        self.looked_up: list[str] = []

    def send_task(self, name, args=(), kwargs=None, **options):
        self.sent.append(
            {"name": name, "args": list(args), "kwargs": dict(kwargs or {}), **options}
        )
        return SimpleNamespace(id=self.task_id)

    def AsyncResult(self, task_id):
        self.looked_up.append(task_id)
        return self._result


class _FakeResult:
    def __init__(self, value=42, ready_after: int = 2) -> None:
        self.id = "task-1"
        self._value = value
        self.ready_after = ready_after
        self.calls = 0
        self.state = "PENDING"

    def ready(self) -> bool:
        self.calls += 1
        if self.calls >= self.ready_after:
            self.state = "SUCCESS"
            return True
        return False

    @property
    def result(self):
        return self._value if self.ready() else None


def test_submit_returns_task_id():
    """``submit`` publishes by name and returns the broker-assigned id."""
    from celery_app import client

    fake = _FakeApp(task_id="abc-123")

    task_id = client.submit("celery_app.tasks.system.ping", app=fake)

    assert task_id == "abc-123"


def test_submit_forwards_arguments_and_options():
    """Arguments, kwargs and publish options reach ``send_task`` unchanged."""
    from celery_app import client

    fake = _FakeApp()

    client.submit(
        "celery_app.tasks.system.echo",
        args=[{"a": 1}],
        kwargs={"flag": True},
        app=fake,
        queue="high_priority",
        priority=9,
    )

    sent = fake.sent[0]
    assert sent["name"] == "celery_app.tasks.system.echo"
    assert sent["args"] == [{"a": 1}]
    assert sent["kwargs"] == {"flag": True}
    assert sent["queue"] == "high_priority"
    assert sent["priority"] == 9


def test_wait_returns_result():
    """``wait`` polls the backend and returns the ready result object."""
    from celery_app import client

    fake_result = _FakeResult(value=42, ready_after=2)
    fake = _FakeApp(result=fake_result)

    result = client.wait("task-1", timeout=5.0, poll_interval=0.0, app=fake)

    assert result.result == 42
    assert fake.looked_up == ["task-1"]
