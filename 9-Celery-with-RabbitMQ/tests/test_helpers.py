"""Unit tests for ``tests.helpers``.

The helpers are exercised with fakes so this module stays import-light and
runs offline; the same functions are used against the real broker in the
integration and e2e suites.
"""

import pytest

pytestmark = pytest.mark.unit


class _Clock:
    """Deterministic monotonic clock: no real sleeping in unit tests."""

    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class _FakeResult:
    def __init__(self, ready_after: int) -> None:
        self.ready_after = ready_after
        self.calls = 0
        self.state = "PENDING"

    def ready(self) -> bool:
        self.calls += 1
        if self.calls >= self.ready_after:
            self.state = "SUCCESS"
            return True
        return False


class _FakeChannel:
    def __init__(self, purged: list[str]) -> None:
        self.purged = purged
        self.closed = False

    def queue_purge(self, queue: str):
        self.purged.append(queue)

        class _PurgeOk:
            message_count = 0

        return _PurgeOk()

    def close(self) -> None:
        self.closed = True


def test_wait_for_result_polls_until_ready():
    """``wait_for_result`` polls instead of sleeping a fixed duration."""
    from tests.helpers import wait_for_result

    clock = _Clock()
    fake = _FakeResult(ready_after=3)

    result = wait_for_result(
        fake, timeout=5.0, poll_interval=0.5, sleep=clock.sleep, monotonic=clock.monotonic
    )

    assert result is fake
    assert fake.calls == 3  # polled three times, not once
    assert clock.now == 1.0  # two intervals of waiting, no fixed sleep


def test_wait_for_result_times_out():
    """A task that never becomes ready raises ``TimeoutError`` at the deadline."""
    from tests.helpers import wait_for_result

    clock = _Clock()
    fake = _FakeResult(ready_after=10_000)

    with pytest.raises(TimeoutError):
        wait_for_result(
            fake,
            timeout=1.0,
            poll_interval=0.5,
            sleep=clock.sleep,
            monotonic=clock.monotonic,
        )

    assert clock.now >= 1.0


def test_purge_queues_empties_lane():
    """``purge_queues`` purges every requested lane once and reports counts."""
    from tests.helpers import purge_queues

    purged: list[str] = []
    counts = purge_queues(
        ("default", "high_priority"),
        channel_factory=lambda: _FakeChannel(purged),
    )

    assert purged == ["default", "high_priority"]
    assert counts == {"default": 0, "high_priority": 0}


def test_purge_queues_survives_missing_queue():
    """A queue that does not exist is reported, not raised."""

    class _Exploding(_FakeChannel):
        def queue_purge(self, queue: str):
            if queue == "missing":
                raise RuntimeError("ChannelClosedByBroker")
            return super().queue_purge(queue)

    from tests.helpers import purge_queues

    purged: list[str] = []
    counts = purge_queues(
        ("missing", "default"),
        channel_factory=lambda: _Exploding(purged),
    )

    assert counts == {"missing": None, "default": 0}
