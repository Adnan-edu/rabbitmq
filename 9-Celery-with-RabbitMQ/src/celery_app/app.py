"""Celery application factory.

Creates the single canonical Celery app, loads configuration from
``config.py``, and registers every task module so workers discover them.

``celery -A celery_app.app`` is the only supported entry point: a second app
in the same repo (the book's ``myapp``) silently bypasses routing and
configuration.
"""

from celery import Celery

#: Task modules registered with the worker. One entry per domain module.
TASK_MODULES = [
    "celery_app.tasks.math",
    "celery_app.tasks.system",
    "celery_app.tasks.io",
    "celery_app.tasks.data",
    "celery_app.tasks.priority",
    "celery_app.tasks.workflows",
    "celery_app.tasks.periodic",
]

app = Celery("celery_app", include=TASK_MODULES)

# Load configuration from celery_app.config (env-driven settings matrix).
app.config_from_object("celery_app.config")

# Structured logging + task lifecycle signal handlers (5.4).
from celery_app import logging as app_logging  # noqa: E402  (after config)

app_logging.install(app)

__all__ = ["app"]


