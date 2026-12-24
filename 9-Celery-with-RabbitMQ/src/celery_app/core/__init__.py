"""Reusable building blocks that tasks delegate to.

Tasks stay thin: they validate, call a helper here, and return JSON-safe
data. Everything in ``core`` is importable without a Celery app.
"""
