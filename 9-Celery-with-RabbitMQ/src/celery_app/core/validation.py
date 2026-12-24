"""Input validation shared by every task (5.3, 5.10).

A task's arguments arrive from a message, which means they are untrusted
input. Validating at the task boundary keeps bad data out of the business
logic and gives the CLI one exception type to render.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

#: Deliberately simple: something before ``@``, a domain, and a TLD of 2+ chars.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


class ValidationError(ValueError):
    """Raised when a task argument fails validation.

    Subclasses :class:`ValueError` so plain ``except ValueError`` still works.
    """


def ensure_email(value: Any, field: str = "email address") -> str:
    """Return ``value`` stripped, or raise :class:`ValidationError`."""
    if not isinstance(value, str) or not _EMAIL_RE.match(value.strip()):
        raise ValidationError(f"invalid {field}: {value!r}")
    return value.strip()


def ensure_non_empty_str(value: Any, field: str = "value") -> str:
    """Return ``value`` stripped, or raise :class:`ValidationError` if empty."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field} must be a non-empty string, got {value!r}")
    return value.strip()


def ensure_int(value: Any, field: str = "value", minimum: int | None = None) -> int:
    """Return ``value`` as an ``int``, rejecting bools and sub-minimum values."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError(f"{field} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise ValidationError(f"{field} must be >= {minimum}, got {value}")
    return value


def ensure_positive_number(value: Any, field: str = "value") -> float:
    """Return ``value`` as a positive ``float``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{field} must be a number, got {value!r}")
    if value <= 0:
        raise ValidationError(f"{field} must be > 0, got {value}")
    return float(value)


def ensure_rows(value: Any, field: str = "rows") -> list[dict]:
    """Return a list of dicts with an ``id`` and an ``int`` ``value``."""
    if not isinstance(value, Iterable) or isinstance(value, (str, bytes, dict)):
        raise ValidationError(f"{field} must be a list, got {value!r}")

    rows = list(value)
    for row in rows:
        if not isinstance(row, dict) or "id" not in row or "value" not in row:
            raise ValidationError(f"each {field} entry needs 'id' and 'value': {row!r}")
        if isinstance(row["value"], bool) or not isinstance(row["value"], (int, float)):
            raise ValidationError(f"'value' must be numeric: {row!r}")
    return rows


__all__ = [
    "ValidationError",
    "ensure_email",
    "ensure_int",
    "ensure_non_empty_str",
    "ensure_positive_number",
    "ensure_rows",
]
