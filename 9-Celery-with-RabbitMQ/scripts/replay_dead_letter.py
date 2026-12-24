#!/usr/bin/env python3
"""Replay dead letters back onto a work lane (chapter 5.6).

A dead-letter queue is only useful if you can act on it: inspect, fix the bug,
then replay. Replay **never** re-queues blindly — it increments a ``retries``
header so the same poison message cannot loop forever, and it publishes to the
original lane (or an explicit ``--target-queue``).

Usage:
    python scripts/replay_dead_letter.py --limit 10
    python scripts/replay_dead_letter.py --limit 1 --target-queue default
    python scripts/replay_dead_letter.py --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, "src")))

from celery_app.routing import DEAD_LETTER_QUEUE, DEFAULT_QUEUE  # noqa: E402


def _connection_parameters():
    """Build pika parameters from ``CELERY_BROKER_URL``/``CELERY_TLS``/``RABBITMQ_*``."""
    from celery_app.pika_connection import connection_parameters

    return connection_parameters()


def _first_death_queue(headers: dict) -> str | None:
    """Return the queue RabbitMQ dead-lettered the message from, if recorded.

    RabbitMQ sets ``x-first-death-queue`` (and ``x-death[0]['queue']``); it
    never sets ``x-original-queue``.
    """
    value = headers.get("x-first-death-queue")
    if value:
        return value.decode() if isinstance(value, bytes) else str(value)

    deaths = headers.get("x-death")
    if isinstance(deaths, (list, tuple)) and deaths:
        first = deaths[0]
        if isinstance(first, dict):
            for key in ("queue", b"queue"):
                value = first.get(key)
                if value:
                    return value.decode() if isinstance(value, bytes) else str(value)
    return None


def replay(
    limit: int = 10,
    target_queue: str | None = None,
    dry_run: bool = False,
) -> dict:
    """Move up to ``limit`` messages from ``dead_letter`` back onto a lane.

    Args:
        limit: Maximum number of messages to replay.
        target_queue: Destination queue; defaults to the message's
            ``x-first-death-queue`` header (falling back to
            ``x-death[0]['queue']``), then to the ``default`` lane.
        dry_run: Inspect without republishing or acking.

    Returns:
        ``{"replayed": n, "tasks": [task names], "targets": [queues]}``.
    """
    import pika

    connection = pika.BlockingConnection(_connection_parameters())
    channel = connection.channel()
    # Publisher confirms: only ack a dead letter after the broker has
    # confirmed the replay publish, so a rejected publish cannot lose work.
    channel.confirm_delivery()
    replayed: list[str] = []
    targets: list[str] = []

    try:
        for _ in range(max(0, limit)):
            frame, properties, body = channel.basic_get(
                queue=DEAD_LETTER_QUEUE, auto_ack=False
            )
            if frame is None:
                break

            headers = dict(properties.headers or {})
            task_name = headers.get("task", "<unknown>")
            destination = (
                target_queue
                or _first_death_queue(headers)
                or DEFAULT_QUEUE
            )
            # Bound the replay loop: the counter is visible to the task and to
            # the next operator inspecting the dead-letter queue.
            headers["retries"] = int(headers.get("retries", 0) or 0) + 1

            if dry_run:
                channel.basic_nack(delivery_tag=frame.delivery_tag, requeue=True)
            else:
                channel.basic_publish(
                    exchange="",
                    routing_key=destination,
                    body=body,
                    properties=pika.BasicProperties(
                        headers=headers,
                        content_type=properties.content_type or "application/json",
                        content_encoding=properties.content_encoding,
                        delivery_mode=2,
                        priority=properties.priority,
                        correlation_id=properties.correlation_id,
                    ),
                )
                channel.basic_ack(delivery_tag=frame.delivery_tag)

            replayed.append(str(task_name))
            targets.append(destination)

            if dry_run:
                break  # nack(requeue=True) leaves the message at the head
    finally:
        channel.close()
        connection.close()

    return {"replayed": len(replayed), "tasks": replayed, "targets": targets}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Replay dead-lettered tasks.")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--target-queue",
        help="destination lane (default: x-first-death-queue, then default)",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = replay(
        limit=args.limit, target_queue=args.target_queue, dry_run=args.dry_run
    )

    if args.json:
        print(json.dumps(report))
    else:
        print(f"replayed: {report['replayed']}")
        for task, target in zip(report["tasks"], report["targets"]):
            print(f"  {task} -> {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
