"""Tests for the result/status API (5.7).

The first test is pure logic (a fake ``AsyncResult``); the other two talk to
the Redis backend, which is why they carry the ``integration`` marker.
"""

import uuid

import pytest


class _FakeResult:
    """Stand-in for ``AsyncResult`` with a fixed task meta."""

    def __init__(self, state: str, info, traceback=None) -> None:
        self.id = "task-1"
        self.state = state
        self.info = info
        self.traceback = traceback

    def successful(self) -> bool:
        return self.state == "SUCCESS"

    def failed(self) -> bool:
        return self.state == "FAILURE"


class _FakeApp:
    def __init__(self, result) -> None:
        self._result = result
        self.forgotten: list[str] = []
        self.revoked: list[tuple] = []

    def AsyncResult(self, task_id):
        return self._result

    @property
    def control(self):
        """Celery exposes ``app.control`` as a property; mirror that here."""

        class _Control:
            def __init__(self, outer):
                self.outer = outer

            def revoke(self, task_id, terminate=False, **kwargs):
                self.outer.revoked.append((task_id, terminate))

        return _Control(self)


@pytest.mark.unit
def test_status_dict_has_expected_keys():
    """``status`` normalises Celery meta into a stable public dict."""
    from celery_app import client

    fake = _FakeResult(
        "SUCCESS",
        {
            "name": "celery_app.tasks.math.add",
            "args": [1, 2],
            "worker": "worker@host",
            "queue": "default",
            "date_done": "2026-01-01T00:00:00",
            "result": 3,
        },
    )

    status = client.status("task-1", app=_FakeApp(fake))

    assert set(status) == {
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
    }
    assert status["state"] == "SUCCESS"
    assert status["result"] == 3
    assert status["worker"] == "worker@host"


@pytest.mark.unit
def test_status_reports_failure_without_raising():
    """A failed task is reported, not raised, so a UI can render it."""
    from celery_app import client

    fake = _FakeResult("FAILURE", ValueError("division by zero"), "trace...")

    status = client.status("task-1", app=_FakeApp(fake))

    assert status["state"] == "FAILURE"
    assert status["result"] is None
    assert "division by zero" in status["error"]
    assert status["traceback"] == "trace..."


@pytest.mark.unit
def test_revoke_and_forget_are_forwarded():
    """``revoke`` terminates through control; ``forget`` deletes the cached result."""
    from celery_app import client

    forgotten: list[str] = []
    fake = _FakeResult("SUCCESS", {"result": 1})
    fake.forget = lambda: forgotten.append(fake.id)
    app = _FakeApp(fake)

    client.revoke("task-1", app=app, terminate=True)
    client.forget("task-1", app=app)

    assert app.revoked == [("task-1", True)]
    assert forgotten == ["task-1"]


@pytest.mark.integration
def test_pending_before_execution(broker_app):
    """An unknown task id is ``PENDING``, not an error (5.7)."""
    from celery_app import client

    status = client.status(f"never-sent-{uuid.uuid4().hex}", app=broker_app)

    assert status["state"] == "PENDING"
    assert status["result"] is None


@pytest.mark.integration
def test_forget_removes_result(broker_app):
    """``forget`` drops a stored result from the backend (5.7)."""
    from celery_app import client

    task_id = f"forget-{uuid.uuid4().hex}"
    broker_app.backend.store_result(task_id, 42, "SUCCESS")

    assert client.status(task_id, app=broker_app)["state"] == "SUCCESS"

    client.forget(task_id, app=broker_app)

    assert client.status(task_id, app=broker_app)["state"] == "PENDING"

