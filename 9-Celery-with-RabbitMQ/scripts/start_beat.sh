#!/usr/bin/env bash
# Start the Celery Beat scheduler (chapter 5.9).
#
# Exactly ONE Beat instance may run per schedule, otherwise every periodic task
# fires twice. The PID-file guard below refuses to start a second one.
#
# Usage:
#   ./scripts/start_beat.sh
#
# Environment:
#   CELERY_LOG_LEVEL  - log level (default: info)
#   CELERY_BEAT_TEST  - "1" adds the 2-second test entry (used by pytest)
#
# The schedule's *last run times* live in logs/celerybeat-schedule (a local
# shelve file), not in Redis — see errata E5. Deleting that file resets the
# schedule; a database-backed schedule needs django-celery-beat.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
export PYTHONPATH="$PROJECT_DIR/src:${PYTHONPATH:-}"

mkdir -p "$PROJECT_DIR/logs"
SCHEDULE="$PROJECT_DIR/logs/celerybeat-schedule"
PIDFILE="$PROJECT_DIR/logs/celerybeat.pid"
LOG_FILE="$PROJECT_DIR/logs/beat.log"

if [[ -f "$PIDFILE" ]]; then
  EXISTING_PID="$(cat "$PIDFILE" 2>/dev/null || true)"
  if [[ -n "$EXISTING_PID" ]] && kill -0 "$EXISTING_PID" 2>/dev/null; then
    echo "error: Beat is already running (pid $EXISTING_PID)." >&2
    echo "       Running two schedulers duplicates every periodic task." >&2
    exit 1
  fi
  echo "Removing stale pidfile ($PIDFILE)"
  rm -f "$PIDFILE"
fi

echo "Starting Celery Beat..."
echo "  Schedule file: $SCHEDULE"
echo "  PID file:      $PIDFILE"
echo "  Log file:      $LOG_FILE"

cd "$PROJECT_DIR"
exec celery -A celery_app.app beat \
  --loglevel="${CELERY_LOG_LEVEL:-info}" \
  --schedule="$SCHEDULE" \
  --pidfile="$PIDFILE" \
  2>&1 | tee -a "$LOG_FILE"
