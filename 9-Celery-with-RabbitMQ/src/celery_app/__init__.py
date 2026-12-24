"""Celery application package backed by RabbitMQ."""

from .app import app

__all__ = ["app"]
