"""Unit tests for queue introspection (5.4).

Chapter bug E9: ``queue_declare(passive=True)`` on a queue that does not exist
raises ``ChannelClosedByBroker`` and closes the channel. A monitoring script
must survive that and keep reporting the *other* queues.
"""

import pytest

pytestmark = pytest.mark.unit


class _ClosedByBroker(Exception):
    """Stand-in for ``pika.exceptions.ChannelClosedByBroker``."""


class _Method:
    def __init__(self, messages: int, consumers: int = 0) -> None:
        self.message_count = messages
        self.consumer_count = consumers


class _Declared:
    def __init__(self, messages: int, consumers: int = 0) -> None:
        self.method = _Method(messages, consumers)


class _Channel:
    """Fake channel: ``missing`` queues close the channel, like RabbitMQ does."""

    def __init__(self, counts: dict[str, int], factories: list) -> None:
        self.counts = counts
        self.factories = factories
        self.closed = False

    def queue_declare(self, queue: str, passive: bool = False):
        assert passive is True, "monitoring must never declare a real queue"
        if queue not in self.counts:
            self.closed = True
            raise _ClosedByBroker(f"NOT_FOUND - no queue '{queue}'")
        return _Declared(self.counts[queue])

    def close(self) -> None:
        self.closed = True


def _factory(counts: dict[str, int]):
    factories: list[_Channel] = []

    def make():
        channel = _Channel(counts, factories)
        factories.append(channel)
        return channel

    return make, factories


def test_queue_depth_survives_missing_queue():
    """A missing queue reports ``None``; the remaining queues still report."""
    from scripts.check_queues import collect_queue_stats

    factory, _ = _factory({"default": 4, "dead_letter": 1})

    stats = collect_queue_stats(
        ("default", "missing", "dead_letter"), channel_factory=factory
    )

    assert stats["missing"]["messages"] is None
    assert stats["default"]["messages"] == 4
    assert stats["dead_letter"]["messages"] == 1


def test_queue_depth_uses_a_fresh_channel_per_queue():
    """Each queue gets its own channel, so one closure cannot blind the report."""
    from scripts.check_queues import collect_queue_stats

    factory, channels = _factory({"default": 0, "missing": 0})

    collect_queue_stats(("missing", "default"), channel_factory=factory)

    assert len(channels) == 2
    assert all(channel.closed for channel in channels)


def test_queue_depth_reports_consumers():
    """The report includes consumers, not just depth (AMQP has no unacked)."""
    from scripts.check_queues import collect_queue_stats

    factory, _ = _factory({"default": 2})

    stats = collect_queue_stats(("default",), channel_factory=factory)

    assert set(stats["default"]) == {"messages", "consumers"}
