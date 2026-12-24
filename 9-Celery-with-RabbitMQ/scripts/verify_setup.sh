#!/usr/bin/env bash
# Verify the Celery + RabbitMQ setup end to end (chapter 5.2).
#
#   broker reachable -> queues declared -> worker answers inspect ping ->
#   a real task is published and its result comes back
#
# Usage:
#   ./scripts/verify_setup.sh
#
# Exit code 0 means every step passed; the first failing step exits non-zero.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
export PYTHONPATH="$PROJECT_DIR/src:${PYTHONPATH:-}"

cd "$PROJECT_DIR"

echo "==> 1/4 Broker reachable"
python - <<'PY'
import socket, sys
from celery_app.pika_connection import broker_address

host, port, _tls = broker_address()
try:
    with socket.create_connection((host, port), timeout=5):
        print(f"    {host}:{port} reachable")
except OSError as exc:
    sys.exit(f"    cannot reach {host}:{port}: {exc}")
PY

echo "    broker URL: $(python -c 'from celery_app.config import redacted_broker_url; print(redacted_broker_url())')"

echo "==> 2/4 Queues declared"
python - <<'PY'
from celery_app.app import app
from celery_app.routing import CELERY_QUEUES

name = CELERY_QUEUES[0].name
with app.connection_for_write() as connection:
    channel = connection.default_channel
    for queue in CELERY_QUEUES:
        queue(connection).declare()
        print(f"    declared {queue.name} (rk={queue.routing_key})")
PY

echo "==> 3/4 Worker responds to inspect ping"
if ! celery -A celery_app.app inspect ping --timeout 5; then
  echo "    no worker answered; start one with ./scripts/start_worker.sh" >&2
  exit 1
fi

echo "==> 4/4 Publish celery_app.tasks.system.ping and expect pong"
RESULT="$(python scripts/run_task.py --task celery_app.tasks.system.ping --wait --timeout 20)"
echo "    $RESULT"
python - "$RESULT" <<'PY'
import json, sys
payload = json.loads(sys.argv[1])
if payload.get("result") != "pong":
    sys.exit(f"    expected pong, got {payload!r}")
print("    pong received - broker, worker and result backend are wired end to end")
PY

echo
echo "==> Queue depths"
python scripts/check_queues.py 2>/dev/null || echo "    (check_queues.py arrives in Phase 3)"
echo
echo "==> Worker stats"
celery -A celery_app.app inspect stats 2>/dev/null | head -30 || true

echo
echo "verify_setup: OK"
