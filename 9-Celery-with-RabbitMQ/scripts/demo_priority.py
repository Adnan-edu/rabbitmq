#!/usr/bin/env python3
"""Demonstrate RabbitMQ message priority inside one queue (chapter 5.5).

The demo is deliberately deterministic:

1. purge the lane and clear the observation list,
2. publish bulk work at priority 1, then critical work at priority 9 —
   while **no worker is running**, so the messages queue up,
3. start a single worker with ``-c 1`` on that lane,
4. read back the order the tasks were consumed in.

Two caveats the chapter gets wrong (errata E1/E2):

* on RabbitMQ **higher numbers are more urgent** (Redis is the opposite);
* priority only orders messages *inside* a queue — cross-queue order is not
  guaranteed, which is why urgent work gets its own lane.

Usage:
    python scripts/demo_priority.py
    python scripts/demo_priority.py --lane high_priority --bulk 5 --critical 2
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
sys.path.insert(0, os.path.join(PROJECT_DIR, "src"))
sys.path.insert(0, PROJECT_DIR)

from celery_app import client  # noqa: E402
from celery_app.routing import BULK_PRIORITY, CRITICAL_PRIORITY, HIGH_PRIORITY_QUEUE  # noqa: E402
from celery_app.tasks.priority import ENTRY_KEY  # noqa: E402


def purge_lane(lane: str) -> int:
    """Empty ``lane`` so previous runs cannot pollute the observation."""
    import pika

    from scripts.check_queues import _connection_parameters

    connection = pika.BlockingConnection(_connection_parameters())
    channel = connection.channel()
    try:
        purged = channel.queue_purge(queue=lane)
        return int(getattr(purged, "message_count", 0))
    finally:
        channel.close()
        connection.close()


def clear_entries() -> None:
    """Drop the Redis observation list."""
    from celery_app.tasks.priority import _redis

    _redis().delete(ENTRY_KEY)


def publish(lane: str, bulk: int, critical: int) -> int:
    """Publish bulk work first, then critical work, into the same lane."""
    for index in range(bulk):
        client.submit(
            "celery_app.tasks.priority.bulk_task",
            kwargs={"label": f"bulk-{index + 1}"},
            queue=lane,
            priority=BULK_PRIORITY,
        )
    for index in range(critical):
        client.submit(
            "celery_app.tasks.priority.critical_task",
            kwargs={"label": f"critical-{index + 1}"},
            queue=lane,
            priority=CRITICAL_PRIORITY,
        )
    return bulk + critical


def read_order(expected: int, timeout: float) -> list[str]:
    """Poll the Redis list until ``expected`` entries arrive."""
    from celery_app.tasks.priority import _redis

    store = _redis()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        entries = [item.decode() if isinstance(item, bytes) else item for item in store.lrange(ENTRY_KEY, 0, -1)]
        if len(entries) >= expected:
            return entries
        time.sleep(0.2)
    raise TimeoutError(f"only {len(entries)}/{expected} tasks ran within {timeout}s")


def lane_consumers(lane: str) -> int:
    """Return how many consumers are attached to ``lane`` right now."""
    from scripts.check_queues import collect_queue_stats

    return int(collect_queue_stats((lane,))[lane]["consumers"] or 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Priority ordering demo.")
    parser.add_argument("--lane", default=HIGH_PRIORITY_QUEUE)
    parser.add_argument("--bulk", type=int, default=5)
    parser.add_argument("--critical", type=int, default=2)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument(
        "--force",
        action="store_true",
        help="run even if the lane already has consumers (order may not be observable)",
    )
    args = parser.parse_args(argv)

    # A second consumer on the same lane splits the messages, so the observed
    # order would prove nothing. Refuse instead of reporting a false negative.
    existing = lane_consumers(args.lane)
    if existing and not args.force:
        print(
            f"error: {existing} consumer(s) already attached to '{args.lane}'.\n"
            "       Priority ordering is only observable with a single consumer.\n"
            "       Stop the lanes (Ctrl+C in start_workers.sh) or pass --force.",
            file=sys.stderr,
        )
        return 2

    print(f"Purging {args.lane} (dropped {purge_lane(args.lane)} stale messages)")
    clear_entries()

    total = publish(args.lane, args.bulk, args.critical)
    print(f"Published {args.bulk} bulk (priority {BULK_PRIORITY}) then "
          f"{args.critical} critical (priority {CRITICAL_PRIORITY}) to {args.lane}")

    project_dir = PROJECT_DIR
    env = {**os.environ, "PYTHONPATH": os.path.join(project_dir, "src")}
    worker = subprocess.Popen(
        [
            sys.executable, "-m", "celery",
            "-A", "celery_app.app", "worker",
            "-Q", args.lane,
            "-n", "demo-priority@%h",
            "-c", "1",
            "--loglevel=warning",
        ],
        cwd=project_dir,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        order = read_order(total, args.timeout)
    finally:
        worker.terminate()
        try:
            worker.wait(timeout=10)
        except subprocess.TimeoutExpired:  # pragma: no cover
            worker.kill()

    print("\nConsumption order:")
    for index, entry in enumerate(order, start=1):
        print(f"  {index}. {entry}")

    labels = [entry.rsplit(":", 1)[0] for entry in order]
    critical_positions = [i for i, label in enumerate(labels) if label.startswith("critical")]
    bulk_positions = [i for i, label in enumerate(labels) if label.startswith("bulk")]
    ok = max(critical_positions) < min(bulk_positions)

    print("\nRESULT:", "critical work was consumed before bulk work" if ok else "ORDER NOT PRESERVED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
