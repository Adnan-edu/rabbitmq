"""Unit tests for the configuration contract.

These tests encode the settings matrix from PLANS.md §5. They are pure
unit tests: no broker and no Redis connection is opened.
"""

import importlib

import pytest

pytestmark = pytest.mark.unit


def test_result_backend_is_redis(monkeypatch):
    """Results live in Redis so any process can read them (5.2, 5.7)."""
    import importlib

    from celery_app import config

    monkeypatch.delenv("CELERY_RESULT_BACKEND", raising=False)
    reloaded = importlib.reload(config)
    try:
        assert reloaded.result_backend == "redis://localhost:6379/0"
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_broker_url_from_env(monkeypatch):
    """The broker URL is assembled from ``RABBITMQ_*`` variables (5.1, 5.10)."""
    from celery_app import config

    monkeypatch.setenv("RABBITMQ_HOST", "rabbit.internal")
    monkeypatch.setenv("RABBITMQ_PORT", "5673")
    monkeypatch.setenv("RABBITMQ_USER", "celery_user")
    monkeypatch.setenv("RABBITMQ_PASSWORD", "s3cret")
    monkeypatch.setenv("RABBITMQ_VHOST", "celery_vhost")
    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("CELERY_TLS", raising=False)

    assert (
        config.build_broker_url()
        == "pyamqp://celery_user:s3cret@rabbit.internal:5673/celery_vhost"
    )


def test_broker_url_defaults_to_guest_localhost_root(monkeypatch):
    """With no environment set, chapters 1-8 defaults are preserved."""
    from celery_app import config

    for name in (
        "CELERY_BROKER_URL",
        "CELERY_TLS",
        "RABBITMQ_HOST",
        "RABBITMQ_PORT",
        "RABBITMQ_USER",
        "RABBITMQ_PASSWORD",
        "RABBITMQ_VHOST",
    ):
        monkeypatch.delenv(name, raising=False)

    assert config.build_broker_url() == "pyamqp://guest:guest@localhost:5672//"


def test_queue_type_defaults_to_classic(monkeypatch):
    """Queues default to ``classic``; ``quorum`` is opt-in via ``QUEUE_TYPE``."""
    from celery_app import config

    monkeypatch.delenv("QUEUE_TYPE", raising=False)
    assert config.queue_type() == "classic"

    monkeypatch.setenv("QUEUE_TYPE", "quorum")
    assert config.queue_type() == "quorum"


def test_explicit_broker_url_wins(monkeypatch):
    """``CELERY_BROKER_URL`` overrides every individual variable."""
    from celery_app import config

    monkeypatch.setenv("CELERY_BROKER_URL", "amqp://explicit:explicit@example:5672//")
    monkeypatch.setenv("RABBITMQ_HOST", "ignored")

    assert config.build_broker_url() == "amqp://explicit:explicit@example:5672//"


def test_config_reloaded_from_env(monkeypatch):
    """Re-importing ``config`` re-reads the environment (config is env-driven)."""
    monkeypatch.setenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/9")

    from celery_app import config

    reloaded = importlib.reload(config)
    try:
        assert reloaded.result_backend == "redis://localhost:6379/9"
    finally:
        monkeypatch.undo()
        importlib.reload(config)


def test_logging_registers_task_signals(celery_app):
    """Structured logging hooks the lifecycle signals (5.4)."""
    from celery.signals import task_failure, task_postrun, task_prerun, task_retry

    from celery_app import logging as app_logging

    app_logging.install(celery_app)

    for signal in (task_prerun, task_postrun, task_failure, task_retry):
        assert signal.has_listeners(), f"no handler registered for {signal.name}"

    # The task log line must carry the correlation fields (id + name).
    assert "%(task_id)s" in celery_app.conf.worker_task_log_format
    assert "%(task_name)s" in celery_app.conf.worker_task_log_format


def test_prefetch_multiplier_per_lane():
    """Prefetch is tuned per lane, not once for the whole deployment (5.4, 5.8).

    ``1`` keeps priorities meaningful and spreads long tasks; a higher value
    absorbs bursts of small tasks. One process cannot have two values, so each
    lane is a separate worker.
    """
    from celery_app.routing import LANES

    assert LANES["high"].prefetch == 1
    assert LANES["default_io"].prefetch == 2
    assert LANES["cpu"].prefetch == 1
    assert LANES["low"].prefetch == 2


def test_lanes_cover_every_work_queue():
    """Every work lane is assigned to exactly one worker profile."""
    from celery_app.routing import LANES, work_queue_names

    assigned = [queue for lane in LANES.values() for queue in lane.queues]

    assert sorted(assigned) == sorted(work_queue_names())
    assert len(assigned) == len(set(assigned)), "a lane is consumed twice"


def test_beat_entries_reference_registered_tasks(celery_app):
    """Every ``beat_schedule`` entry names a task the worker knows (5.9)."""
    from celery_app import config
    from celery_app.app import app

    app.loader.import_default_modules()

    assert config.BEAT_SCHEDULE, "no schedule declared"
    for name, entry in config.BEAT_SCHEDULE.items():
        assert "task" in entry, f"{name} has no task"
        assert entry["task"] in app.tasks, f"{name} -> unknown task {entry['task']}"
        assert entry["schedule"] is not None, f"{name} has no schedule"


def test_beat_timezone_is_utc(celery_app):
    """Beat is pinned to UTC, and the schedule is exposed as ``beat_schedule``."""
    from celery_app import config

    assert config.timezone == "UTC"
    assert config.enable_utc is True
    # config_from_object reads ``beat_schedule``; ``BEAT_SCHEDULE`` alone would
    # be ignored by Celery.
    assert config.beat_schedule is config.BEAT_SCHEDULE


def test_no_guest_credentials_when_user_set(monkeypatch):
    """Dedicated credentials are used, and never echoed in clear text (5.10)."""
    from celery_app import config

    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("CELERY_TLS", raising=False)
    monkeypatch.setenv("RABBITMQ_HOST", "rabbit.internal")
    monkeypatch.setenv("RABBITMQ_PORT", "5672")
    monkeypatch.setenv("RABBITMQ_USER", "celery_user")
    monkeypatch.setenv("RABBITMQ_PASSWORD", "sup3r-secret")
    monkeypatch.setenv("RABBITMQ_VHOST", "celery_vhost")

    url = config.build_broker_url()

    assert "guest" not in url
    assert url == "pyamqp://celery_user:sup3r-secret@rabbit.internal:5672/celery_vhost"

    # Logs and script banners must not print the password.
    redacted = config.redacted_broker_url()
    assert "sup3r-secret" not in redacted
    assert "celery_user" in redacted


def test_tls_env_switches_to_amqps(monkeypatch):
    """``CELERY_TLS=1`` produces an ``amqps`` URL *and* a ``broker_use_ssl`` dict."""
    import importlib
    import ssl

    from celery_app import config

    monkeypatch.setenv("CELERY_TLS", "1")
    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    monkeypatch.delenv("RABBITMQ_PORT", raising=False)
    monkeypatch.setenv("RABBITMQ_HOST", "rabbit.internal")

    reloaded = importlib.reload(config)
    try:
        assert reloaded.broker_url.startswith("amqps://")
        assert ":5671/" in reloaded.broker_url
        assert reloaded.broker_use_ssl is not None
        assert reloaded.broker_use_ssl["cert_reqs"] == ssl.CERT_REQUIRED
    finally:
        monkeypatch.undo()
        importlib.reload(config)





