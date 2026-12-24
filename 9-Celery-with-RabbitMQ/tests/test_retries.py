"""Unit tests for the retry/backoff policy (5.6).

Backoff is exponential with a cap, and jitter is bounded so a fleet of
workers cannot retry in lockstep (a thundering herd).
"""

import pytest

pytestmark = pytest.mark.unit


def test_backoff_grows_exponentially():
    """Attempts 0-3 wait 1, 2, 4 and 8 seconds."""
    from celery_app.core.retry import backoff

    assert [backoff(attempt) for attempt in range(4)] == [1.0, 2.0, 4.0, 8.0]


def test_backoff_is_capped():
    """A high attempt count is clamped to ``cap`` instead of exploding."""
    from celery_app.core.retry import backoff

    assert backoff(10, base=2, cap=60) == 60.0
    assert backoff(0, base=2, cap=0.5) == 0.5


def test_jitter_stays_within_bounds():
    """Jittered delays stay inside ``[0, uncapped delay]``."""
    from celery_app.core.retry import backoff

    # Deterministic "random": jitter picks the middle of the window.
    assert backoff(2, jitter=True, random_fn=lambda: 0.5) == 2.0
    assert backoff(2, jitter=True, random_fn=lambda: 0.0) == 0.0
    assert backoff(2, jitter=True, random_fn=lambda: 1.0) == 4.0


def test_backoff_rejects_negative_attempts():
    """A negative attempt is a programming error, not a silent success."""
    from celery_app.core.retry import backoff

    with pytest.raises(ValueError, match="attempt"):
        backoff(-1)
