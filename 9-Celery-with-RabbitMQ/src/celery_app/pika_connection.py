"""Build pika connection parameters from the same environment as Celery.

The CLI scripts (``check_queues.py``, ``replay_dead_letter.py``), the readiness
probes in ``scripts/_common.sh`` and the test helpers must all reach the same
broker as the Celery app. They therefore honour ``CELERY_BROKER_URL`` (which
overrides every ``RABBITMQ_*`` variable) and ``CELERY_TLS=1`` (amqps on port
5671 with the mutual-TLS certificates used by ``broker_use_ssl``).

``pika`` and the Celery config are imported inside functions so unit tests can
import this module without paying for either.
"""

from __future__ import annotations

import os
from urllib.parse import unquote, urlparse


def _broker_url() -> str:
    from celery_app.config import build_broker_url

    return build_broker_url()


def broker_address() -> tuple[str, int, bool]:
    """Return ``(host, port, tls)`` for the configured broker."""
    parsed = urlparse(_broker_url())
    host = parsed.hostname or os.getenv("RABBITMQ_HOST", "localhost")
    tls = parsed.scheme == "amqps" or os.getenv("CELERY_TLS", "0").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    port = parsed.port or (5671 if tls else 5672)
    return host, port, tls


def _virtual_host(parsed) -> str:
    raw = parsed.path or "/"
    if raw == "/":
        return "/"
    value = unquote(raw[1:]) if raw.startswith("/") else unquote(raw)
    return value or "/"


def _credentials(parsed) -> tuple[str, str]:
    if parsed.username is None:
        return "guest", "guest"
    return unquote(parsed.username), unquote(parsed.password or "")


def _ssl_options(host: str):
    import ssl

    import pika

    from celery_app.config import build_broker_use_ssl

    config = build_broker_use_ssl() or {}
    ca_certs = config.get(
        "ca_certs", os.getenv("TLS_CA_CERT", "deploy/certs/ca.pem")
    )
    certfile = config.get(
        "certfile", os.getenv("TLS_CLIENT_CERT", "deploy/certs/client.pem")
    )
    keyfile = config.get(
        "keyfile", os.getenv("TLS_CLIENT_KEY", "deploy/certs/client-key.pem")
    )
    context = ssl.create_default_context(cafile=ca_certs)
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_cert_chain(certfile=certfile, keyfile=keyfile)
    return pika.SSLOptions(context, server_hostname=host)


def connection_parameters():
    """Return ``pika.ConnectionParameters`` for the configured broker."""
    import pika

    parsed = urlparse(_broker_url())
    host, port, tls = broker_address()
    user, password = _credentials(parsed)
    return pika.ConnectionParameters(
        host=host,
        port=port,
        virtual_host=_virtual_host(parsed),
        credentials=pika.PlainCredentials(user, password),
        ssl_options=_ssl_options(host) if tls else None,
        connection_attempts=1,
        socket_timeout=5,
        blocked_connection_timeout=5,
    )
