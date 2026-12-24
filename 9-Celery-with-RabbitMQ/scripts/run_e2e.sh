#!/usr/bin/env bash
# One command, whole stack: broker + Redis + workers (+ Beat) + pytest.
#
# Usage:
#   ./scripts/run_e2e.sh                  # tier fast (default/io lanes only)
#   ./scripts/run_e2e.sh --tier full      # every lane, Beat, priority + retry suites
#
# What it does:
#   1. docker compose up -d (rabbitmq + redis); skipped when CI=true or SKIP_COMPOSE=1
#   2. polls protocol-level readiness (AMQP, Redis PING, celery inspect ping)
#   3. starts the worker lanes (start_worker.sh or start_workers.sh)
#   4. full tier: starts Beat as well
#   5. runs pytest with the matching marker expression
#   6. dumps queue depths + the dead-letter count into logs/e2e/
#   7. tears the workers down on EXIT, leaves containers running for inspection
#
# Exit code is pytest's: 0 means the functional surface under test is green.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
export PYTHONPATH="$PROJECT_DIR/src:${PYTHONPATH:-}"
# shellcheck source=scripts/_common.sh
source "$SCRIPT_DIR/_common.sh"

TIER="fast"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --tier)    TIER="${2:-}"; shift 2 ;;
    --tier=*)  TIER="${1#*=}"; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "error: unknown argument '$1'" >&2; exit 2 ;;
  esac
done

case "$TIER" in
  fast|full) ;;
  *) echo "error: --tier must be 'fast' or 'full', got '$TIER'" >&2; exit 2 ;;
esac

LOG_DIR="$PROJECT_DIR/logs/e2e"
mkdir -p "$LOG_DIR"
RUN_STAMP="$(date +%Y%m%d-%H%M%S)"
SUMMARY="$LOG_DIR/run-${RUN_STAMP}-${TIER}.txt"

WORKER_PID=""
BEAT_PID=""

cleanup() {
  local exit_code=$?
  set +e
  if [[ -n "$BEAT_PID" ]] && kill -0 "$BEAT_PID" 2>/dev/null; then
    kill "$BEAT_PID" 2>/dev/null || true
  fi
  if [[ -n "$WORKER_PID" ]] && kill -0 "$WORKER_PID" 2>/dev/null; then
    kill "$WORKER_PID" 2>/dev/null || true
  fi
  pkill -f "celery -A celery_app.app worker" 2>/dev/null || true
  wait 2>/dev/null || true
  echo "Logs: $SUMMARY"
  exit "$exit_code"
}
trap cleanup EXIT INT TERM

cd "$PROJECT_DIR"

echo "=== run_e2e tier=$TIER at $RUN_STAMP ===" | tee "$SUMMARY"

echo "==> 1/6 Starting broker and result backend"
if [[ "${CI:-}" == "true" || "${CI:-}" == "1" || "${SKIP_COMPOSE:-0}" == "1" ]]; then
  echo "    skipping 'docker compose up -d' (CI/SKIP_COMPOSE set; using running services)"
else
  docker compose up -d 2>&1 | tail -3
fi

echo "==> 2/6 Waiting for readiness"
wait_for_broker 60
wait_for_redis 60
echo "    rabbitmq + redis ready"

echo "==> 3/6 Starting workers ($TIER)"
if [[ "$TIER" == "full" ]]; then
  "$SCRIPT_DIR/start_workers.sh" > "$LOG_DIR/workers-${RUN_STAMP}.log" 2>&1 &
  WORKER_PID=$!
else
  CELERY_QUEUES="default,io" CELERY_CONCURRENCY=2 \
    "$SCRIPT_DIR/start_worker.sh" -n "e2e-fast@%h" > "$LOG_DIR/worker-${RUN_STAMP}.log" 2>&1 &
  WORKER_PID=$!
fi
wait_for_workers 60
echo "    workers answering inspect ping"

if [[ "$TIER" == "full" ]]; then
  echo "==> 4/6 Starting Beat"
  "$SCRIPT_DIR/start_beat.sh" > "$LOG_DIR/beat-${RUN_STAMP}.log" 2>&1 &
  BEAT_PID=$!
  sleep 2
else
  echo "==> 4/6 Beat skipped (tier fast)"
fi

if [[ "$TIER" == "full" ]]; then
  MARKER_EXPR="e2e or slow"
  KEYWORD_EXPR=""
else
  MARKER_EXPR="e2e and not slow"
  # Priority/DLQ/burst/Beat suites need their own lanes or a scheduler.
  KEYWORD_EXPR="not priority and not dead_letter and not burst and not periodic and not chord"
fi

echo "==> 5/6 Running pytest (markers: $MARKER_EXPR ${KEYWORD_EXPR:+; keyword: $KEYWORD_EXPR})"
set +e
if [[ -n "$KEYWORD_EXPR" ]]; then
  python -m pytest -m "$MARKER_EXPR" -k "$KEYWORD_EXPR" -q --timeout=120 2>&1 | tee -a "$SUMMARY"
else
  python -m pytest -m "$MARKER_EXPR" -q --timeout=180 2>&1 | tee -a "$SUMMARY"
fi
PYTEST_STATUS=${PIPESTATUS[0]}
set -e

echo "==> 6/6 Queue state after the run"
{
  echo
  echo "--- queue depths ---"
  python scripts/check_queues.py || true
  echo
  echo "--- dead-letter queue ---"
  python scripts/check_queues.py --queues dead_letter --json || true
  echo
  echo "--- pytest exit code: $PYTEST_STATUS ---"
} | tee -a "$SUMMARY"

exit "$PYTEST_STATUS"
