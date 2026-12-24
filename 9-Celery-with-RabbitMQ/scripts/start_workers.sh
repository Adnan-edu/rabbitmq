#!/usr/bin/env bash
# Start every worker lane (chapter 5.8).
#
# The lane table comes from celery_app/routing.py via ``python -m celery_app.lanes``
# so queue names, concurrency and prefetch cannot drift between shell and Python.
#
# Usage:
#   ./scripts/start_workers.sh
#   ./scripts/start_workers.sh --lanes high default_io    # subset
#
# Each lane is a separate process because a Celery worker has exactly one
# prefetch multiplier and one pool. Sharing one process across lanes would make
# priority and long-running work compete for the same prefetched slots.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
export PYTHONPATH="$PROJECT_DIR/src:${PYTHONPATH:-}"

SELECTED=()
if [[ "${1:-}" == "--lanes" ]]; then
  shift
  SELECTED=("$@")
fi

PIDS=()

cleanup() {
  if [[ ${#PIDS[@]} -gt 0 ]]; then
    echo
    echo "Stopping ${#PIDS[@]} worker lane(s)..."
    for pid in "${PIDS[@]}"; do
      kill "$pid" 2>/dev/null || true
    done
    wait 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

mkdir -p "$PROJECT_DIR/logs"

while read -r name queues concurrency prefetch pool max_tasks; do
  if [[ ${#SELECTED[@]} -gt 0 ]]; then
    match=0
    for want in "${SELECTED[@]}"; do
      [[ "$want" == "$name" ]] && match=1
    done
    [[ "$match" == "1" ]] || continue
  fi

  echo "Starting lane '$name': -Q $queues -c $concurrency --prefetch-multiplier $prefetch"
  "$SCRIPT_DIR/start_worker.sh" \
    -Q "$queues" \
    -n "${name}@%h" \
    -c "$concurrency" \
    -P "$pool" \
    --prefetch-multiplier "$prefetch" \
    --max-tasks-per-child "$max_tasks" \
    >> "$PROJECT_DIR/logs/lanes-${name}.log" 2>&1 &
  PIDS+=("$!")
done < <(python -m celery_app.lanes)

if [[ ${#PIDS[@]} -eq 0 ]]; then
  echo "error: no lanes matched" >&2
  exit 1
fi

echo "${#PIDS[@]} lane(s) running. Logs: logs/lanes-*.log, logs/worker.log. Ctrl+C stops all."
wait
