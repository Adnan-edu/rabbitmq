"""Payload encryption for data in transit through the broker (5.10).

TLS protects the *connection*; it does not stop a broker operator, a management
UI export or a dead-letter dump from reading a message. Encrypting the payload
itself closes that gap — and a tampered token fails authentication instead of
being deserialized.

This module deliberately has **no Celery import**: it is a plain library the
tasks and producers call.
"""

from __future__ import annotations

import base64
import json
import os
from typing import Any

#: Environment variable holding the Fernet key.
KEY_ENV = "TASK_PAYLOAD_KEY"


class PayloadError(ValueError):
    """Raised when a payload cannot be encrypted, decrypted or authenticated."""


def _normalise_key(key: str | bytes | None) -> bytes:
    """Return a valid Fernet key, or raise :class:`PayloadError`."""
    raw: Any = key if key is not None else os.getenv(KEY_ENV)
    if not raw:
        raise PayloadError(
            f"{KEY_ENV} is not set; refusing to handle a payload unencrypted"
        )
    if isinstance(raw, str):
        raw = raw.encode()
    try:
        base64.urlsafe_b64decode(raw)
    except Exception as exc:  # noqa: BLE001 - any decoding failure is the same error
        raise PayloadError(f"{KEY_ENV} is not a valid Fernet key") from exc
    return raw


def encrypt(payload: Any, key: str | bytes | None = None) -> str:
    """Encrypt a JSON-serializable payload into an opaque token.

    Args:
        payload: Any JSON-safe value.
        key: Fernet key; defaults to ``TASK_PAYLOAD_KEY``.

    Returns:
        A URL-safe base64 token (JSON-serializable, safe to put in a message).

    Raises:
        PayloadError: If no key is configured or the key is invalid.
    """
    from cryptography.fernet import Fernet

    plaintext = json.dumps(payload, sort_keys=True).encode()
    return Fernet(_normalise_key(key)).encrypt(plaintext).decode()


def decrypt(token: str, key: str | bytes | None = None) -> Any:
    """Decrypt a token produced by :func:`encrypt`.

    Args:
        token: The token returned by :func:`encrypt`.
        key: Fernet key; defaults to ``TASK_PAYLOAD_KEY``.

    Returns:
        The original payload.

    Raises:
        PayloadError: If the token is tampered with, truncated, or encrypted
            with a different key. No partial or garbage value is ever returned.
    """
    from cryptography.fernet import Fernet, InvalidToken

    try:
        plaintext = Fernet(_normalise_key(key)).decrypt(str(token).encode())
    except InvalidToken as exc:
        raise PayloadError(
            "payload failed authentication: tampered token or wrong key"
        ) from exc

    try:
        return json.loads(plaintext)
    except json.JSONDecodeError as exc:
        raise PayloadError("payload is not valid JSON after decryption") from exc


__all__ = ["KEY_ENV", "PayloadError", "decrypt", "encrypt"]
