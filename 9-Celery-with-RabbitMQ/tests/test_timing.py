"""Unit tests for execution-time measurement (5.4)."""

import pytest

pytestmark = pytest.mark.unit


def test_timed_reports_elapsed_ms():
    """``timed`` wraps a helper and reports elapsed milliseconds."""
    from celery_app.core.timing import timed

    ticks = iter([1.000, 1.250])

    @timed(clock=lambda: next(ticks))
    def work():
        return 7

    assert work() == {"ok": True, "elapsed_ms": 250.0, "result": 7}


def test_timed_zero_for_instant_work():
    """An instant call reports ``0.0`` rather than skipping the field."""
    from celery_app.core.timing import timed

    ticks = iter([5.0, 5.0])

    @timed(clock=lambda: next(ticks))
    def work():
        return "done"

    observed = work()

    assert observed["elapsed_ms"] == 0.0
    assert observed["result"] == "done"


def test_timed_does_not_swallow_errors():
    """A failing helper still raises; timing must not hide failures."""
    from celery_app.core.timing import timed

    clock = iter([0.0, 1.0])

    @timed(clock=lambda: next(clock))
    def boom():
        raise RuntimeError("nope")

    with pytest.raises(RuntimeError, match="nope"):
        boom()
