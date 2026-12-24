"""Workflow demos: group fan-out and chord fan-in (5.3, 5.7).

The chord callback only fires once every header task has succeeded, and it
receives the list of results. That fan-in requires a *persistent* result
backend — with ``rpc://`` a chord cannot work at all, which is one of the
reasons Phase 0 moved results to Redis.
"""

from __future__ import annotations

from celery import chord, group

from celery_app.app import app


@app.task(name="celery_app.tasks.workflows.summarize")
def summarize(results: list) -> dict:
    """Fold a group's results into one JSON-safe summary.

    Args:
        results: Values returned by the chord header tasks.

    Returns:
        ``{"sum": total, "count": len(results)}``.
    """
    values = [int(value) for value in results]
    return {"sum": sum(values), "count": len(values)}


def build_group(values) -> group:
    """Return a group of ``add(value, 0)`` signatures (fan-out)."""
    from celery_app.tasks.math import add

    return group(add.s(value, 0) for value in values)


def build_chord(values):
    """Return a chord: fan-out over ``values``, fan-in to ``summarize``."""
    return chord(build_group(values))(summarize.s())


@app.task(name="celery_app.tasks.workflows.run_chord")
def run_chord(values: list[int]) -> dict:
    """Publish the chord and return its id (the callback's result lives there).

    Args:
        values: Numbers to add up in parallel.

    Returns:
        ``{"chord_id": <id>, "parts": len(values)}``.
    """
    async_result = build_chord(values)
    return {"chord_id": async_result.id, "parts": len(values)}
