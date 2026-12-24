#!/usr/bin/env bash
# Start a Celery worker backed by RabbitMQ.
#
# Usage:
#   ./scripts/start_worker.sh
#   ./scripts/start_worker.sh -Q default,io -n default@%h -c 4 --pool prefork
#
# Options (long form mirrors the celery CLI):
#   -Q, --queues QUEUES        comma-separated lanes this worker consumes
#   -n, --hostname NAME        worker name, e.g. high@%h
#   -c, --concurrency N        pool size
#   -P, --pool POOL            prefork (CPU) or threads (I/O)
#       --max-tasks-per-child N  recycle the pool process after N tasks
#
# Environment:
#   CELERY_LOG_LEVEL   - log level (default: info)
#   CELERY_CONCURRENCY - worker concurrency (default: 1)
#   CELERY_QUEUES      - lanes to consume (default: every declared lane)
#   CELERY_WORKER_NAME - worker name (default: worker@<hostname>)
#
# Output is appended to logs/worker.log so failures are inspectable after a demo
# (and so tests/test_e2e.py::test_failure_logged has a file to read).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
SRC_DIR="$PROJECT_DIR/src"

export PYTHONPATH="$SRC_DIR:${PYTHONPATH:-}"

CELERY_LOG_LEVEL="${CELERY_LOG_LEVEL:-info}"
CELERY_CONCURRENCY="${CELERY_CONCURRENCY:-1}"
QUEUES="${CELERY_QUEUES:-}"
WORKER_NAME="${CELERY_WORKER_NAME:-worker@%h}"
POOL="${CELERY_POOL:-prefork}"
MAX_TASKS_PER_CHILD="${CELERY_MAX_TASKS_PER_CHILD:-100}"
PREFETCH="${CELERY_PREFETCH_MULTIPLIER:-}"

EXTRA_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    -Q|--queues)             QUEUES="$2"; shift 2 ;;
    -n|--hostname)           WORKER_NAME="$2"; shift 2 ;;
    -c|--concurrency)        CELERY_CONCURRENCY="$2"; shift 2 ;;
    -P|--pool)               POOL="$2"; shift 2 ;;
    --prefetch-multiplier)   PREFETCH="$2"; shift 2 ;;
    --max-tasks-per-child)   MAX_TASKS_PER_CHILD="$2"; shift 2 ;;
    --loglevel)              CELERY_LOG_LEVEL="$2"; shift 2 ;;
    *)                       EXTRA_ARGS+=("$1"); shift ;;
  esac
done

mkdir -p "$PROJECT_DIR/logs"
LOG_FILE="$PROJECT_DIR/logs/worker.log"

CMD=(celery -A celery_app.app worker
  --loglevel="$CELERY_LOG_LEVEL"
  --concurrency="$CELERY_CONCURRENCY"
  --pool="$POOL"
  --max-tasks-per-child="$MAX_TASKS_PER_CHILD")

if [[ -n "$QUEUES" ]]; then
  CMD+=(-Q "$QUEUES")
else
  # Default to the *work* lanes only. Consuming ``dead_letter`` here would
  # re-execute poison messages and dead-letter them again, forever.
  WORK_LANES="$(python -c 'from celery_app.routing import work_queue_names; print(",".join(work_queue_names()))')"
  CMD+=(-Q "$WORK_LANES")
fi
if [[ -n "$WORKER_NAME" ]]; then
  CMD+=(-n "$WORKER_NAME")
fi
if [[ -n "$PREFETCH" ]]; then
  CMD+=(--prefetch-multiplier "$PREFETCH")
fi
if [[ ${#EXTRA_ARGS[@]} -gt 0 ]]; then
  CMD+=("${EXTRA_ARGS[@]}")
fi

echo "Starting Celery worker..."
echo "  Broker:              $(python -c 'from celery_app.config import redacted_broker_url; print(redacted_broker_url())')"
# Declare exchanges/queues/bindings first: the dead-letter lane is never
# consumed, so no worker would otherwise bind it (and dead letters would be
# silently dropped).
python -m celery_app.topology >/dev/null
echo "  Queues:              ${QUEUES:-<every declared lane>}"
echo "  Worker name:         $WORKER_NAME"
echo "  Concurrency:         $CELERY_CONCURRENCY"
echo "  Pool:                $POOL"
echo "  Prefetch:            ${PREFETCH:-<config default>}"
echo "  Max tasks per child: $MAX_TASKS_PER_CHILD"
echo "  Log file:            $LOG_FILE"

cd "$PROJECT_DIR"
"${CMD[@]}" 2>&1 | tee -a "$LOG_FILE"

