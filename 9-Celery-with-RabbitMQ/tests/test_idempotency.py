"""Unit tests for the idempotency helper (5.3, 5.6, 5.9).

Re-delivery is normal in at-least-once systems: a worker can die after doing
the work but before acking, so RabbitMQ delivers the message again. ``once``
turns "has this key been seen?" into a single Redis ``SET NX`` round trip.
"""

import pytest

pytestmark = pytest.mark.unit


class _FakeRedis:
    """Records ``SET NX`` calls and remembers expiries, no server needed."""

    def __init__(self, now: float = 0.0) -> None:
        self.now = now
        self.values: dict[str, str] = {}
        self.expiries: dict[str, int] = {}
        self.deadlines: dict[str, float] = {}

    def _expire_if_needed(self, key: str) -> None:
        deadline = self.deadlines.get(key)
        if deadline is not None and self.now >= deadline:
            self.values.pop(key, None)
            self.deadlines.pop(key, None)

    def set(self, key, value, nx=False, ex=None):
        self._expire_if_needed(key)
        if nx and key in self.values:
            return None
        self.values[key] = value
        if ex is not None:
            self.expiries[key] = ex
            self.deadlines[key] = self.now + ex
        return True

    def exists(self, key) -> int:
        self._expire_if_needed(key)
        return int(key in self.values)


def test_second_execution_is_noop():
    """The same key succeeds once; the replay reports "already done"."""
    from celery_app.core.idempotency import once

    fake = _FakeRedis()

    assert once("task-123", ttl=60, client=fake) is True
    assert once("task-123", ttl=60, client=fake) is False


def test_dedupe_key_expires():
    """The dedupe key carries a TTL, so it cannot grow Redis forever."""
    from celery_app.core.idempotency import once

    fake = _FakeRedis()

    assert once("task-456", ttl=30, client=fake) is True
    assert fake.expiries["celery_once:task-456"] == 30

    fake.now += 31  # simulate the TTL elapsing
    assert once("task-456", ttl=30, client=fake) is True


def test_distinct_keys_both_run():
    """Different task ids are independent."""
    from celery_app.core.idempotency import once

    fake = _FakeRedis()

    assert once("a", ttl=60, client=fake) is True
    assert once("b", ttl=60, client=fake) is True
