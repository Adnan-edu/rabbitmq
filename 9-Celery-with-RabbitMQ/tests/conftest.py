"""Pytest configuration and fixtures.

``pyproject.toml`` puts ``src`` on the import path (``pythonpath = ["src"]``),
so no ``sys.path`` surgery happens here.

The Celery app is session-scoped and switched to eager mode for unit tests:
tasks execute inline, with no broker and no worker. Tests marked ``e2e`` or
``integration`` skip with an explicit reason when the broker/Redis are not
reachable, instead of hanging until a timeout (risk R8).
"""

import pytest


@pytest.fixture(scope="session")
def celery_app():
    """Return the configured Celery app, in eager mode, for the whole session."""
    from celery_app.app import app

    previous_eager = app.conf.task_always_eager
    previous_propagates = app.conf.task_eager_propagates

    app.conf.task_always_eager = True
    app.conf.task_eager_propagates = True

    yield app

    app.conf.task_always_eager = previous_eager
    app.conf.task_eager_propagates = previous_propagates


def pytest_collection_modifyitems(config, items):
    """Skip broker-dependent tests with a reason when the stack is not running."""
    from tests.helpers import broker_reachable, redis_reachable

    broker_ok = broker_reachable()
    redis_ok = redis_reachable()

    skip_e2e = pytest.mark.skip(
        reason="e2e test needs RabbitMQ on localhost:5672 — run ./scripts/run_e2e.sh"
    )
    skip_integration = pytest.mark.skip(
        reason="integration test needs Redis/RabbitMQ — run docker compose up -d"
    )

    for item in items:
        if "e2e" in item.keywords and not broker_ok:
            item.add_marker(skip_e2e)
        elif "integration" in item.keywords and not redis_ok:
            item.add_marker(skip_integration)


@pytest.fixture
def eager_app(celery_app):
    """Explicit alias: this test runs tasks inline (unit tier)."""
    return celery_app


@pytest.fixture
def broker_app(celery_app):
    """Run this test through the real broker, then restore eager mode.

    Eager mode hides broker behaviour (retries, dead-lettering, priorities),
    so every e2e test opts out of it *and* the teardown puts it back —
    otherwise test-module ordering changes the next module's behaviour.
    """
    previous = celery_app.conf.task_always_eager
    celery_app.conf.task_always_eager = False
    try:
        yield celery_app
    finally:
        celery_app.conf.task_always_eager = previous


@pytest.fixture
def celery_worker(celery_app):
    """Placeholder: a real worker is started by ``scripts/run_e2e.sh``."""
    return celery_app

