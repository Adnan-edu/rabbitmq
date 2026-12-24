"""Execution-time measurement (5.4).

A tiny decorator, not a framework: it wraps a helper so the task returns
``{"ok", "elapsed_ms", "result"}``. Errors are never swallowed — a wrapper
that hides failures would make retries invisible.
"""

from __future__ import annotations

import functools
import time
from typing import Any, Callable


def timed(func: Callable | None = None, *, clock: Callable[[], float] = time.perf_counter):
    """Measure how long the decorated callable takes.

    Args:
        func: The callable to wrap (supports ``@timed`` and ``@timed()``).
        clock: Monotonic clock used for the measurement; injectable so unit
            tests do not depend on wall-clock time.

    Returns:
        A wrapper returning ``{"ok": True, "elapsed_ms": <float>, "result": <value>}``.
    """

    def decorator(fn: Callable):
        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> dict:
            started = clock()
            value = fn(*args, **kwargs)
            elapsed_ms = round((clock() - started) * 1000, 3)
            return {"ok": True, "elapsed_ms": elapsed_ms, "result": value}

        return wrapper

    if func is not None:
        return decorator(func)
    return decorator


__all__ = ["timed"]
