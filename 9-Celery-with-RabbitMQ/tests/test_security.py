"""Security tests: payload encryption, input validation, TLS config (5.10).

Everything here runs offline — the point is that these rules are enforced
before any I/O happens.
"""

import pytest
from cryptography.fernet import Fernet

pytestmark = pytest.mark.unit


def _key() -> str:
    return Fernet.generate_key().decode()


def test_fernet_roundtrip(monkeypatch):
    """An encrypted payload decrypts back to the original value."""
    from celery_app import security

    monkeypatch.setenv("TASK_PAYLOAD_KEY", _key())

    token = security.encrypt({"user": "user@example.com", "amount": 10})

    assert token != '{"amount": 10, "user": "user@example.com"}'
    assert security.decrypt(token) == {"user": "user@example.com", "amount": 10}


def test_tampered_token_rejected(monkeypatch):
    """A modified token fails authentication instead of decrypting to garbage."""
    from celery_app import security

    monkeypatch.setenv("TASK_PAYLOAD_KEY", _key())
    token = security.encrypt({"user": "user@example.com"})

    tampered = token[:-4] + ("AAAA" if not token.endswith("AAAA") else "BBBB")

    with pytest.raises(security.PayloadError):
        security.decrypt(tampered)


def test_missing_key_is_an_error_not_plaintext(monkeypatch):
    """Without a key the helper refuses, rather than sending data in the clear."""
    from celery_app import security

    monkeypatch.delenv("TASK_PAYLOAD_KEY", raising=False)

    with pytest.raises(security.PayloadError, match="TASK_PAYLOAD_KEY"):
        security.encrypt({"secret": 1})


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com/report",          # plaintext transport
        "https://evil.example.org/report",    # not allow-listed
        "file:///etc/passwd",                 # local file read (SSRF)
    ],
)
def test_fetch_url_rejects_http_and_unknown_host(celery_app, url):
    """``fetch_url`` only accepts allow-listed HTTPS hosts (SSRF guard)."""
    from celery_app.tasks.io import fetch_url

    with pytest.raises(ValueError):
        fetch_url.apply(args=(url,))


def test_fetch_url_accepts_allow_listed_https(celery_app, monkeypatch):
    """An allow-listed HTTPS URL is accepted (the guard is not a blanket refusal)."""
    from celery_app import tasks

    monkeypatch.setenv("FETCH_ALLOWED_HOSTS", "example.com")
    allowed = tasks.io.validate_url("https://example.com/report")

    assert allowed == "https://example.com/report"


def test_encrypted_payload_task_decrypts(monkeypatch):
    """The worker-side demo task decrypts a payload produced by the client."""
    from celery_app import security
    from celery_app.tasks.io import decrypt_and_process

    monkeypatch.setenv("TASK_PAYLOAD_KEY", _key())
    token = security.encrypt({"order_id": 7})

    result = decrypt_and_process.apply(args=(token,)).result

    assert result == {"order_id": 7}
