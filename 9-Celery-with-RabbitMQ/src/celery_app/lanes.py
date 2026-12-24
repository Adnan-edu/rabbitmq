"""Print the lane table, so shell scripts cannot drift from ``routing.py``.

``scripts/start_workers.sh`` reads this output instead of hard-coding queue
names, concurrency and prefetch. One source of truth, two languages (5.8).

Output: one line per lane, space separated::

    <name> <queues> <concurrency> <prefetch> <pool> <max_tasks_per_child>

Usage:
    python -m celery_app.lanes
"""

from __future__ import annotations

from celery_app.routing import LANES, MAX_TASKS_PER_CHILD


def render() -> str:
    """Return the lane table as shell-friendly lines."""
    lines = []
    for lane in LANES.values():
        lines.append(
            f"{lane.name} {lane.queue_argument} {lane.concurrency} "
            f"{lane.prefetch} {lane.pool} {MAX_TASKS_PER_CHILD}"
        )
    return "\n".join(lines)


def main() -> int:
    """Print the lane table and exit."""
    print(render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
