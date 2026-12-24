#!/usr/bin/env bash
# Start Flower, the Celery monitoring UI (chapter 5.4).
#
# Usage:
#   ./scripts/start_flower.sh            # http://localhost:5555
#
# Environment:
#   FLOWER_PORT        - HTTP port (default: 5555)
#   FLOWER_BASIC_AUTH  - "user:password" to protect the UI
#
# Flower reads the same broker and backend as the workers, so it shows live
# task events (worker_send_task_events = True in config.py).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
export PYTHONPATH="$PROJECT_DIR/src:${PYTHONPATH:-}"

FLOWER_PORT="${FLOWER_PORT:-5555}"
mkdir -p "$PROJECT_DIR/logs"

AUTH_ARGS=()
if [[ -n "${FLOWER_BASIC_AUTH:-}" ]]; then
  AUTH_ARGS=(--basic_auth="$FLOWER_BASIC_AUTH")
fi

echo "Starting Flower on http://localhost:$FLOWER_PORT (db: logs/flower.db)"
cd "$PROJECT_DIR"
celery -A celery_app.app flower \
  --port="$FLOWER_PORT" \
  --persistent \
  --db="$PROJECT_DIR/logs/flower.db" \
  "${AUTH_ARGS[@]}"
