#!/usr/bin/env python3
"""Publish a Celery task and optionally wait for its result.

The producer talks to the broker by task *name*, so it never imports the
task module (separation of concerns, 5.3) and never needs a worker's code on
its import path. Arguments are JSON only — no bespoke syntax.

Examples:
    python scripts/run_task.py --task celery_app.tasks.system.ping --wait
    python scripts/run_task.py --task celery_app.tasks.math.add --args '[4, 4]' --wait
    python scripts/run_task.py --task celery_app.tasks.system.echo \\
        --args '[{"a": 1}]' --queue high_priority --priority 9
"""

from __future__ import annotations

import argparse
import json
import os
import sys

# Allow ``python scripts/run_task.py`` without exporting PYTHONPATH first.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, "src")))

from celery_app import client  # noqa: E402  (path bootstrap above)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Publish a task through RabbitMQ.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--task", help="registered task name, e.g. celery_app.tasks.system.ping")
    parser.add_argument("--args", default="[]", help="JSON array of positional arguments")
    parser.add_argument("--kwargs", default="{}", help="JSON object of keyword arguments")
    parser.add_argument("--queue", help="override the routed queue")
    parser.add_argument("--priority", type=int, help="message priority (higher = more urgent on RabbitMQ)")
    parser.add_argument("--countdown", type=float, help="delay in seconds before the task may run")
    parser.add_argument("--expires", type=float, help="broker-side TTL in seconds; expired tasks never run")
    parser.add_argument("--headers", default="{}", help="JSON object of custom headers")
    parser.add_argument("--wait", action="store_true", help="block until the task is ready")
    parser.add_argument("--progress", action="store_true", help="render PROGRESS meta while waiting")
    parser.add_argument("--timeout", type=float, default=30.0, help="seconds to wait with --wait")
    parser.add_argument("--print-id", action="store_true", help="print only the task id")

    # Result API (5.7): inspect or cancel an existing task instead of publishing.
    results = parser.add_mutually_exclusive_group()
    results.add_argument("--status", metavar="TASK_ID", help="print the task's status dict")
    results.add_argument("--revoke", metavar="TASK_ID", help="cancel a task")
    results.add_argument("--forget", metavar="TASK_ID", help="delete a stored result")
    parser.add_argument("--terminate", action="store_true", help="with --revoke: kill a running task")
    return parser.parse_args(argv)



def build_options(args: argparse.Namespace) -> dict:
    """Map CLI flags to Celery publish options, omitting unset values."""
    options: dict = {}
    if args.queue:
        options["queue"] = args.queue
    if args.priority is not None:
        options["priority"] = args.priority
    if args.countdown is not None:
        options["countdown"] = args.countdown
    if args.expires is not None:
        options["expires"] = args.expires
    headers = json.loads(args.headers)
    if headers:
        options["headers"] = headers
    return options


def main(argv: list[str] | None = None) -> int:
    """Publish a task, or inspect/cancel one with ``--status``/``--revoke``/``--forget``."""
    args = parse_args(argv)

    # Result API paths: no publishing, no --task required (5.7).
    if args.status:
        print(json.dumps(client.status(args.status), indent=2, default=str))
        return 0
    if args.revoke:
        client.revoke(args.revoke, terminate=args.terminate)
        print(json.dumps({"task_id": args.revoke, "revoked": True, "terminate": args.terminate}))
        return 0
    if args.forget:
        client.forget(args.forget)
        print(json.dumps({"task_id": args.forget, "forgotten": True}))
        return 0

    if not args.task:
        print("error: --task is required", file=sys.stderr)
        return 2

    try:
        positional = json.loads(args.args)
        keyword = json.loads(args.kwargs)
    except json.JSONDecodeError as exc:
        print(f"error: --args/--kwargs must be JSON: {exc}", file=sys.stderr)
        return 2

    if not isinstance(positional, list) or not isinstance(keyword, dict):
        print("error: --args must be a JSON array and --kwargs a JSON object", file=sys.stderr)
        return 2

    task_id = client.submit(args.task, args=positional, kwargs=keyword, **build_options(args))

    if args.print_id:
        print(task_id)
        return 0

    payload = {"task_id": task_id, "task": args.task, "state": "PENDING"}
    if args.progress:
        try:
            result = client.wait_progress(task_id, timeout=args.timeout)
        except TimeoutError as exc:
            print(json.dumps({**payload, "state": "TIMEOUT", "error": str(exc)}))
            return 1
    elif args.wait:
        try:
            result = client.wait(task_id, timeout=args.timeout)
        except TimeoutError as exc:
            print(json.dumps({**payload, "state": "TIMEOUT", "error": str(exc)}))
            return 1
    else:
        result = None

    if result is not None:
        status = client.status(task_id)
        payload.update(state=status["state"], result=status["result"], error=status["error"])

    print(json.dumps(payload))
    return 0 if payload.get("state") in ("PENDING", "SUCCESS") else 1



if __name__ == "__main__":
    raise SystemExit(main())
