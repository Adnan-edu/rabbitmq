"""I/O-bound tasks: email, image and HTTP work (5.1, 5.3, 5.10).

Every task validates its input, delegates to a pure/simulated helper and
returns JSON-safe data (never an SMTP object or a file handle — those cannot
be stored in the result backend).

The side effects are simulated on purpose: the demo must run offline, and the
shape of the task (validate -> act -> return a receipt) is what the chapter is
teaching. ``fetch_url`` still enforces the real security rules — HTTPS only and
an allow-list of hosts — because that is the part worth copying.
"""

from __future__ import annotations

import os
from urllib.parse import urlsplit

from celery_app import security
from celery_app.app import app
from celery_app.core.counters import record_execution
from celery_app.core.timing import timed
from celery_app.core.validation import (
    ValidationError,
    ensure_email,
    ensure_non_empty_str,
    ensure_positive_number,
)

#: Hosts ``fetch_url`` may talk to. Override with a comma-separated env var.
DEFAULT_ALLOWED_HOSTS = "example.com,api.example.com"


def allowed_hosts() -> frozenset[str]:
    """Return the allow-listed hostnames (``FETCH_ALLOWED_HOSTS``)."""
    raw = os.getenv("FETCH_ALLOWED_HOSTS", DEFAULT_ALLOWED_HOSTS)
    return frozenset(host.strip().lower() for host in raw.split(",") if host.strip())


def validate_url(url: str) -> str:
    """Validate a URL against the SSRF guard.

    Rules (chapter 5.10): HTTPS only, and the host must be allow-listed. An
    internal address, a ``file://`` path or a plaintext endpoint is rejected
    before any I/O happens.

    Args:
        url: The URL to validate.

    Returns:
        The URL, unchanged, when valid.

    Raises:
        ValidationError: If the scheme or host is not allowed.
    """
    candidate = ensure_non_empty_str(url, "url")
    parsed = urlsplit(candidate)

    if parsed.scheme != "https":
        raise ValidationError(f"only https URLs are allowed, got {parsed.scheme!r}")

    host = (parsed.hostname or "").lower()
    hosts = allowed_hosts()
    if host not in hosts:
        raise ValidationError(
            f"host {host!r} is not allow-listed (allowed: {sorted(hosts)})"
        )

    return candidate



@app.task(name="celery_app.tasks.io.send_email")
def send_email(to: str, subject: str, body: str) -> dict:
    """Simulate sending an email and return a receipt.

    Args:
        to: Recipient address; must look like an email address.
        subject: Non-empty subject line.
        body: Message body.

    Returns:
        ``{"to", "subject", "bytes", "status"}`` — JSON-safe.

    Raises:
        celery_app.core.validation.ValidationError: If an argument is invalid.
    """
    recipient = ensure_email(to)
    clean_subject = ensure_non_empty_str(subject, "subject")
    if not isinstance(body, str):
        raise ValueError(f"body must be a string, got {type(body).__name__}")

    return {
        "to": recipient,
        "subject": clean_subject,
        "bytes": len(body.encode("utf-8")),
        "status": "sent",
    }


@app.task(bind=True, name="celery_app.tasks.io.process_image")
def process_image(self, path: str, width: int | float = 800) -> dict:
    """Simulate resizing an image and generating thumbnails.

    Bound so it can record its own execution count: the burst test proves each
    message ran exactly once (5.8).

    Args:
        path: Source image path or object-store key (never the bytes itself:
            keep messages small — pass a reference, not a blob).
        width: Target width in pixels, must be positive.

    Returns:
        ``{"path", "width", "thumbnails", "status"}``.
    """
    source = ensure_non_empty_str(path, "path")
    target_width = int(ensure_positive_number(width, "width"))

    rendered = timed(_render_thumbnails)(source, target_width)
    record_execution(self.request.id)

    return {
        "path": source,
        "width": target_width,
        "thumbnails": rendered["result"],
        "elapsed_ms": rendered["elapsed_ms"],
        "status": "processed",
    }


def _render_thumbnails(path: str, width: int) -> list[str]:
    """Return the thumbnail keys for an image (the simulated I/O work)."""
    return [f"{path}@{size}w" for size in (160, 320, min(width, 640))]


@app.task(name="celery_app.tasks.io.fetch_url")
def fetch_url(url: str, timeout: float = 5.0) -> dict:
    """Fetch an allow-listed HTTPS URL (simulated I/O, real validation).

    The HTTP call is simulated so the project runs offline; the *guard* is real
    (5.10): a task that takes a URL from a message is an SSRF vector unless the
    scheme and host are constrained.

    Args:
        url: Target URL; must be https and allow-listed.
        timeout: Request timeout in seconds (bounded).

    Returns:
        ``{"url", "status", "bytes"}``.

    Raises:
        celery_app.core.validation.ValidationError: If the URL is not allowed.
    """
    target = validate_url(url)
    ensure_positive_number(timeout, "timeout")

    return {"url": target, "status": 200, "bytes": 0, "status_text": "simulated"}


@app.task(name="celery_app.tasks.io.decrypt_and_process")
def decrypt_and_process(token: str) -> dict:
    """Decrypt a payload produced by ``celery_app.security.encrypt``.

    The producer encrypts, the worker decrypts: a broker dump, a management-UI
    export or a dead letter therefore contains no readable business data.

    Args:
        token: The opaque token from :func:`celery_app.security.encrypt`.

    Returns:
        The decrypted payload (JSON-safe by construction).

    Raises:
        celery_app.security.PayloadError: If the token is tampered with or the
            key is missing.
    """
    payload = security.decrypt(ensure_non_empty_str(token, "token"))
    return payload if isinstance(payload, dict) else {"payload": payload}


