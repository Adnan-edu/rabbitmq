"""Unit tests for Celery tasks.

These tests run tasks synchronously (eager mode) so they do not require
a running worker or RabbitMQ broker. They validate task logic in isolation.
"""

import pytest

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "x, y, expected",
    [
        (4, 6, 10),
        (0, 0, 0),
        (-3, 7, 4),
        (100, 200, 300),
    ],
)
def test_add(celery_app, x, y, expected):
    """``add`` returns the sum of two numbers."""
    from celery_app.tasks.math import add

    result = add.apply(args=(x, y))
    assert result.result == expected


def test_add_task_name(celery_app):
    """The task is registered under the expected name."""
    assert "celery_app.tasks.math.add" in celery_app.tasks


def test_divide(celery_app):
    """``divide`` returns the quotient of two numbers."""
    from celery_app.tasks.math import divide

    result = divide.apply(args=(10, 2))
    assert result.result == 5.0


def test_divide_by_zero(celery_app):
    """``divide`` raises ValueError when the denominator is zero."""
    from celery_app.tasks.math import divide

    with pytest.raises(ValueError, match="division by zero"):
        divide.apply(args=(10, 0))


def test_ping_returns_pong(celery_app):
    """``ping`` is the cheapest round-trip used to verify a live worker (5.1)."""
    from celery_app.tasks.system import ping

    assert ping.apply().result == "pong"


def test_echo_roundtrips_json_types(celery_app):
    """``echo`` returns JSON-safe payloads unchanged (tuple -> list via JSON)."""
    from celery_app.tasks.system import echo

    payload = {
        "text": "hello",
        "int": 7,
        "float": 1.5,
        "bool": True,
        "none": None,
        "list": [1, 2, 3],
        "nested": {"k": ["v", 0]},
    }

    assert echo.apply(args=(payload,)).result == payload


def test_send_email_rejects_malformed_address(celery_app):
    """``send_email`` validates the address instead of handing it to the SMTP layer."""
    from celery_app.tasks.io import send_email

    with pytest.raises(ValueError, match="address"):
        send_email.apply(args=("not-an-address", "Subject", "Body"))


def test_send_email_returns_json_safe_receipt(celery_app):
    """A valid email returns a JSON-safe receipt, not an SMTP object (5.3)."""
    import json

    from celery_app.tasks.io import send_email

    receipt = send_email.apply(args=("user@example.com", "Hi", "Body")).result

    assert json.loads(json.dumps(receipt)) == receipt
    assert receipt["to"] == "user@example.com"


def test_transform_is_pure(celery_app):
    """The transform helper repeats safely: same input, same output, no mutation."""
    from celery_app.tasks.data import transform_data

    rows = [{"id": 1, "value": 10}, {"id": 2, "value": 20}]
    snapshot = [dict(row) for row in rows]

    first = transform_data(rows)
    second = transform_data(rows)

    assert first == second
    assert rows == snapshot  # the argument was not mutated


def test_pipeline_orders_steps(celery_app):
    """``build_pipeline`` chains fetch -> transform -> store, fetch immutable."""
    from celery_app.tasks.data import build_pipeline

    pipeline = build_pipeline("demo")

    task_names = [signature.task for signature in pipeline.tasks]
    assert task_names == [
        "celery_app.tasks.data.fetch_data",
        "celery_app.tasks.data.transform_data",
        "celery_app.tasks.data.store_data",
    ]
    # The seed must not be overwritten by the previous step's (absent) result.
    assert pipeline.tasks[0].immutable is True


def test_progress_task_updates_meta(celery_app, monkeypatch):
    """``progress_task`` publishes ``PROGRESS`` with current/total after each step."""
    from celery_app.tasks.system import progress_task

    updates: list[tuple[str, dict]] = []

    # The backend call is replaced: this test is about the emitted meta, not Redis.
    monkeypatch.setattr(
        progress_task,
        "update_state",
        lambda state=None, meta=None, **kwargs: updates.append((state, meta)),
        raising=False,
    )

    result = progress_task.apply(args=(3, 0)).result

    assert [state for state, _ in updates] == ["PROGRESS", "PROGRESS", "PROGRESS"]
    assert [meta["current"] for _, meta in updates] == [1, 2, 3]
    assert all(meta["total"] == 3 for _, meta in updates)
    assert result == {"current": 3, "total": 3}


def test_periodic_task_is_idempotent(celery_app, monkeypatch):
    """Re-running a periodic task for the same slot is a no-op (5.9).

    Beat can restart, a schedule can be re-sent, an operator can run it by hand:
    the task must be safe to repeat.
    """
    from celery_app.tasks import periodic

    class _FakeRedis:
        def __init__(self) -> None:
            self.keys: dict[str, str] = {}

        def incr(self, key):
            self.keys[key] = str(int(self.keys.get(key, "0")) + 1)
            return int(self.keys[key])

        def expire(self, key, ttl):
            self.expires = getattr(self, "expires", {})
            self.expires[key] = ttl

        def set(self, key, value, nx=False, ex=None):
            if nx and key in self.keys:
                return None
            self.keys[key] = value
            return True

    fake = _FakeRedis()
    monkeypatch.setattr(periodic, "_redis", lambda: fake)

    first = periodic.heartbeat.apply(args=["2026-01-01T00:00"]).result
    second = periodic.heartbeat.apply(args=["2026-01-01T00:00"]).result

    assert first["skipped"] is False
    assert second["skipped"] is True
    assert first["slot"] == second["slot"] == "2026-01-01T00:00"





