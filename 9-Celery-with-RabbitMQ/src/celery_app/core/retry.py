"""Retry policy: exponential backoff with optional full jitter (5.6).

The cap matters more than the curve: an uncapped ``base ** attempt`` reaches
hours within a dozen attempts and pins a worker slot. Jitter matters at
scale — without it every worker retries at the same instant.

Deliberately free of Celery imports so it can be unit-tested and reused by
non-Celery producers.
"""

from __future__ import annotations

import random
from typing import Callable

#: Default first-retry delay multiplier.
DEFAULT_BASE = 2.0

#: Default ceiling, in seconds.
DEFAULT_CAP = 60.0


def backoff(
    attempt: int,
    base: float = DEFAULT_BASE,
    cap: float = DEFAULT_CAP,
    jitter: bool = False,
    random_fn: Callable[[], float] = random.random,
) -> float:
    """Return the delay to wait before retry number ``attempt``.

    Args:
        attempt: Zero-based retry count (``self.request.retries``).
        base: Exponential base; ``base ** attempt``.
        cap: Maximum delay in seconds.
        jitter: When true, multiply the delay by a random factor in [0, 1)
            ("full jitter"), so independent workers do not retry in lockstep.
        random_fn: Injectable random source (tests pass a constant).

    Returns:
        The delay in seconds, rounded to milliseconds.

    Raises:
        ValueError: If ``attempt`` is negative.
    """
    if attempt < 0:
        raise ValueError(f"attempt must be >= 0, got {attempt}")

    delay = min(float(base) ** int(attempt), float(cap))
    if jitter:
        delay *= float(random_fn())
    return round(delay, 3)


__all__ = ["DEFAULT_BASE", "DEFAULT_CAP", "backoff"]
