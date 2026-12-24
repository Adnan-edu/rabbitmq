"""Celery configuration.

Settings are read from the environment so the same code runs against the
chapters 1-8 defaults (``guest`` on vhost ``/``) and against a hardened
deployment (dedicated vhost, TLS) without edits. ``.env.example`` documents
every variable.
"""

import os
from urllib.parse import quote

from celery_app.routing import (
    CELERY_QUEUES,
    CELERY_ROUTES,
    DEFAULT_QUEUE,
    LOW_PRIORITY_QUEUE,
    MAX_PRIORITY,
    queue_type,  # re-exported: routing.py must not import config.py
)

#: Result backend. Redis holds task state so *any* process can read a result,
#: results survive a broker restart and ``result_expires`` applies (5.2, 5.7).
DEFAULT_RESULT_BACKEND = "redis://localhost:6379/0"


def build_broker_url() -> str:
    """Build the AMQP broker URL from the environment.

    ``CELERY_BROKER_URL`` wins when set. Otherwise the URL is assembled from
    ``RABBITMQ_HOST`` / ``RABBITMQ_PORT`` / ``RABBITMQ_USER`` /
    ``RABBITMQ_PASSWORD`` / ``RABBITMQ_VHOST``, with ``CELERY_TLS=1``
    switching the scheme to ``amqps`` on port 5671 (5.10).

    Returns:
        A Celery-compatible broker URL. The default preserves the chapters
        1-8 value ``pyamqp://guest:guest@localhost:5672//``.
    """
    explicit = os.getenv("CELERY_BROKER_URL")
    if explicit:
        return explicit

    tls = os.getenv("CELERY_TLS", "0").lower() in {"1", "true", "yes", "on"}
    scheme = "amqps" if tls else "pyamqp"

    host = os.getenv("RABBITMQ_HOST", "localhost")
    port = os.getenv("RABBITMQ_PORT") or ("5671" if tls else "5672")
    user = quote(os.getenv("RABBITMQ_USER", "guest"), safe="")
    password = quote(os.getenv("RABBITMQ_PASSWORD", "guest"), safe="")
    vhost = os.getenv("RABBITMQ_VHOST", "/")
    # vhost "/" is spelled with a double slash: amqp://host:port//
    path = "/" if vhost in ("", "/") else vhost

    return f"{scheme}://{user}:{password}@{host}:{port}/{path}"


def tls_enabled() -> bool:
    """Return whether ``CELERY_TLS`` switches the connection to TLS (5.10)."""
    return os.getenv("CELERY_TLS", "0").lower() in {"1", "true", "yes", "on"}


def build_broker_use_ssl() -> dict | None:
    """Return Celery's ``broker_use_ssl`` dict, or ``None`` for plaintext.

    TLS is opt-in so chapters 1-8 keep working on port 5672. When enabled the
    client verifies the broker certificate (``CERT_REQUIRED``) and presents its
    own certificate (mutual TLS), matching ``deploy/rabbitmq.conf.example``.
    """
    if not tls_enabled():
        return None

    import ssl

    return {
        "ca_certs": os.getenv("TLS_CA_CERT", "deploy/certs/ca.pem"),
        "certfile": os.getenv("TLS_CLIENT_CERT", "deploy/certs/client.pem"),
        "keyfile": os.getenv("TLS_CLIENT_KEY", "deploy/certs/client-key.pem"),
        "cert_reqs": ssl.CERT_REQUIRED,
    }


def redacted_broker_url() -> str:
    """Return the broker URL with the password masked, for logs and banners.

    Printing the real URL leaks a credential into terminal scrollback, log
    files and CI output — which is exactly what ``start_worker.sh`` used to do.
    """
    url = build_broker_url()
    scheme, _, rest = url.partition("://")
    credentials, at, host_part = rest.partition("@")
    if not at:
        return url
    user, _, _password = credentials.partition(":")
    return f"{scheme}://{user}:***@{host_part}"


# Broker: RabbitMQ via AMQP. Chapters 1-8 keep guest@localhost on vhost "/".
broker_url = build_broker_url()

# TLS settings (None unless CELERY_TLS=1).
broker_use_ssl = build_broker_use_ssl()

# Result backend: Redis by default (cross-process, chords, TTL).
result_backend = os.getenv("CELERY_RESULT_BACKEND", DEFAULT_RESULT_BACKEND)

# Serialization: JSON only. Pickle deserialization is a remote-code-execution
# vector, so it is explicitly excluded (5.2, 5.10).
task_serializer = "json"
result_serializer = "json"
accept_content = ["json"]

# Timezone
timezone = "UTC"
enable_utc = True

# Acknowledgements: ack after execution (at-least-once), requeue a task whose
# worker died mid-flight (5.6, 5.8).
task_acks_late = True
task_reject_on_worker_lost = True

# Celery 5.7 splits the deprecated ``task_acks_on_failure_or_timeout`` into
# these two names (only the new pair is set):
# * ``task_acks_on_failure = False``: ordinary task failures (including an
#   unhandled ``SoftTimeLimitExceeded``) call ``reject(requeue=False)``, so
#   RabbitMQ dead-letters them to ``dead_letter`` instead of looping forever.
# * ``task_acks_on_timeout = True``: a hard ``TimeLimitExceeded`` is
#   acknowledged (dropped). With ``False`` Celery calls
#   ``reject(requeue=True)`` (``celery/worker/request.py``), which requeues
#   the message and risks a hot loop; it does *not* dead-letter it.
task_acks_on_failure = False
task_acks_on_timeout = True

worker_prefetch_multiplier = 1


# Task execution limits
task_soft_time_limit = 30   # seconds; raises SoftTimeLimitExceeded
task_time_limit = 60        # seconds; hard kill after this

# Result persistence and state (5.7)
result_expires = 3600       # seconds; bounds Redis memory
result_extended = True      # store name/args/worker/queue next to the result
task_track_started = True   # enables the STARTED state for status APIs


# Enable task events for monitoring (Flower, ``celery events``, ``inspect``)
worker_send_task_events = True
task_send_sent_event = True

# Worker resilience: survive a broker that is still starting (5.2)
broker_connection_retry_on_startup = True

# Publisher confirms: wait for the broker's ack/nack for every publish. A
# broker-side rejection (for example the bounded ``io`` queue's
# ``x-overflow: reject-publish``) raises ``MessageNacked`` instead of being
# silently dropped. AMQP 0-9-1 still defaults ``mandatory`` to ``False``, so
# an *unroutable* message is acked and silently dropped (no exception);
# confirms cover broker acceptance, not routing or end-to-end delivery.
broker_transport_options = {"confirm_publish": True}


# Routing: one source of truth in routing.py (5.5, 5.8). Declaring the queues
# here is what makes the worker create them with the right arguments.
task_default_queue = DEFAULT_QUEUE
task_queues = CELERY_QUEUES
task_routes = CELERY_ROUTES

# Priorities (5.5). RabbitMQ: higher number = more urgent, bounded by the
# queue's x-max-priority. Ignored entirely on a queue without that argument.
#
# ``task_queue_max_priority`` is deliberately NOT set: Celery then declares
# every queue with ``x-max-priority``, while the consumer declares only the
# lanes that want priorities -- producing PRECONDITION_FAILED on ``default``
# (risk R2). The argument is declared per queue in routing.py instead.
task_default_priority = 5


# ---------------------------------------------------------------------------
# Beat schedule (5.9)
# ---------------------------------------------------------------------------

def every(seconds: float) -> float:
    """Return an interval schedule in seconds (Beat accepts a plain number)."""
    return float(seconds)


def every_minutes(minutes: int):
    """Return a crontab schedule that fires every ``minutes`` minutes."""
    from celery.schedules import crontab

    return crontab(minute=f"*/{minutes}")



def daily_at(hour: int, minute: int = 0):
    """Return a crontab schedule for ``hour:minute`` UTC."""
    from celery.schedules import crontab

    return crontab(hour=hour, minute=minute)


#: Periodic work. ``options.queue`` keeps background jobs off the urgent lane.
#:
#: Note (errata E5): the default ``PersistentScheduler`` stores *last run
#: times* in a local ``shelve`` file (``--schedule``), not in Redis. A schedule
#: stored in a database needs ``django-celery-beat``.
BEAT_SCHEDULE: dict[str, dict] = {
    "heartbeat": {
        "task": "celery_app.tasks.periodic.heartbeat",
        "schedule": every(30),
        # Expire the message before the next tick: a delayed heartbeat is noise.
        "options": {"queue": DEFAULT_QUEUE, "expires": 25},
    },
    "cleanup": {
        "task": "celery_app.tasks.periodic.cleanup",
        "schedule": every_minutes(15),
        "kwargs": {"bucket": "tmp"},
        "options": {"queue": LOW_PRIORITY_QUEUE, "expires": 600},
    },
    "daily-report": {
        "task": "celery_app.tasks.periodic.daily_report",
        "schedule": daily_at(0),
        "options": {"queue": LOW_PRIORITY_QUEUE, "expires": 3600},
    },
}

#: A 2-second entry used only by ``tests/test_e2e.py::test_beat_fires``. Without
#: it, proving Beat works would take 30 seconds (or a 24-hour wait for daily).
if os.getenv("CELERY_BEAT_TEST") == "1":
    BEAT_SCHEDULE["test-tick"] = {
        "task": "celery_app.tasks.periodic.heartbeat",
        "schedule": every(2),
        "options": {"queue": DEFAULT_QUEUE, "expires": 5},
    }

#: Celery reads ``beat_schedule`` through ``config_from_object``.
beat_schedule = BEAT_SCHEDULE




