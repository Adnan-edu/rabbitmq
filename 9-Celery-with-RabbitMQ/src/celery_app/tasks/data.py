"""Data-processing tasks: fetch -> transform -> store (5.3).

The transform step is a *pure function*: same input gives the same output and
the argument is never mutated. That single property is what makes retries
safe — a redelivered task cannot corrupt the data it already processed.
"""

from __future__ import annotations

from celery import chain

from celery_app.app import app
from celery_app.core.counters import record_execution
from celery_app.core.validation import ensure_non_empty_str, ensure_rows

ROWS_PER_SEED = 3


def _build_rows(seed: str) -> list[dict]:
    """Deterministically derive rows from a seed (pure)."""
    width = len(seed)
    return [{"id": i, "value": (width * (i + 1)) % 97} for i in range(ROWS_PER_SEED)]


def _double(rows: list[dict]) -> list[dict]:
    """Return new rows with ``value`` doubled; never mutates ``rows``."""
    return [{"id": row["id"], "value": row["value"] * 2} for row in rows]


@app.task(name="celery_app.tasks.data.fetch_data")
def fetch_data(seed: str) -> list[dict]:
    """Simulate fetching a small batch of records for ``seed``.

    Args:
        seed: Non-empty business key (tenant, report name, date, ...).

    Returns:
        A list of ``{"id", "value"}`` dicts.
    """
    key = ensure_non_empty_str(seed, "seed")
    return _build_rows(key)


@app.task(name="celery_app.tasks.data.transform_data")
def transform_data(rows: list[dict]) -> list[dict]:
    """Double every row's value. Pure: repeatable and mutation-free.

    Args:
        rows: Validated ``{"id", "value"}`` rows.

    Returns:
        A new list of rows.
    """
    return _double(ensure_rows(rows))


@app.task(name="celery_app.tasks.data.store_data")
def store_data(rows: list[dict]) -> dict:
    """Simulate persisting the transformed rows.

    Args:
        rows: Validated rows to store.

    Returns:
        ``{"stored", "total", "status"}``.
    """
    clean_rows = ensure_rows(rows)
    return {
        "stored": len(clean_rows),
        "total": sum(row["value"] for row in clean_rows),
        "status": "stored",
    }


@app.task(bind=True, name="celery_app.tasks.data.aggregate")
def aggregate(self, rows: list[dict]) -> dict:
    """Aggregate rows on the CPU lane (the chapter's CPU-bound example).

    Bound so it can record its own execution count — the burst test asserts
    exactly one execution per message (5.8).

    Args:
        rows: Validated ``{"id", "value"}`` rows.

    Returns:
        ``{"total", "count", "checksum"}``.
    """
    clean_rows = ensure_rows(rows)
    total = sum(row["value"] for row in clean_rows)
    checksum = sum(row["id"] * row["value"] for row in clean_rows) % 1_000_003

    record_execution(self.request.id)

    return {"total": total, "count": len(clean_rows), "checksum": checksum}


def build_pipeline(seed: str):
    """Return the fetch -> transform -> store chain for ``seed``.

    ``fetch_data.si(seed)`` is *immutable*: the chain injects no previous
    result into it, so the seed is never overwritten. Later steps use ``.s()``
    and therefore receive the previous step's return value.

    Args:
        seed: Business key passed to ``fetch_data``.

    Returns:
        A ``celery.chain`` ready to ``apply_async()``.
    """
    return chain(fetch_data.si(seed), transform_data.s(), store_data.s())



@app.task(name="celery_app.tasks.data.run_pipeline")
def run_pipeline(seed: str) -> dict:
    """Publish the three-step pipeline and return its id.

    The task does **not** block on ``.get()``: blocking inside a worker can
    deadlock a single-concurrency lane. Read the final ``store_data`` result
    from the backend with its id.

    Args:
        seed: Business key passed to ``fetch_data``.

    Returns:
        ``{"pipeline_id", "steps"}`` where ``steps`` names the task order.
    """
    pipeline = build_pipeline(seed)
    async_result = pipeline.apply_async()
    return {
        "pipeline_id": async_result.id,
        "steps": [signature.task for signature in pipeline.tasks],
    }
