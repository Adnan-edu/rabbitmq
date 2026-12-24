# Shared readiness helpers. Sourced by run_e2e.sh, verify_setup.sh and
# start_workers.sh so "is it up?" has exactly one implementation (risk R7:
# a fixed `sleep` is why startup tests are flaky).
#
# Probes speak the broker/Redis protocols over the configured network address
# instead of hardcoding container names. That works identically against local
# Compose containers and clean-room CI service containers.

set -euo pipefail

_COMMON_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_COMMON_PROJECT_DIR="$(cd "$_COMMON_DIR/.." && pwd)"

# wait_for_broker <timeout-seconds>
wait_for_broker() {
  local timeout="${1:-60}"
  local deadline=$((SECONDS + timeout))
  while (( SECONDS < deadline )); do
    if (
      cd "$_COMMON_PROJECT_DIR" &&
        PYTHONPATH="$_COMMON_PROJECT_DIR/src:${PYTHONPATH:-}" python - <<'PY' >/dev/null 2>&1
import pika
from celery_app.pika_connection import connection_parameters

connection = pika.BlockingConnection(connection_parameters())
connection.close()
PY
    ); then
      return 0
    fi
    sleep 1
  done
  echo "error: RabbitMQ did not become ready within ${timeout}s" >&2
  return 1
}

# wait_for_redis <timeout-seconds>
wait_for_redis() {
  local timeout="${1:-60}"
  local deadline=$((SECONDS + timeout))
  while (( SECONDS < deadline )); do
    if python - <<'PY' >/dev/null 2>&1
import os
import redis

client = redis.Redis.from_url(
    os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0"),
    socket_connect_timeout=5,
    socket_timeout=5,
)
client.ping()
PY
    then
      return 0
    fi
    sleep 1
  done
  echo "error: Redis did not become ready within ${timeout}s" >&2
  return 1
}

# wait_for_workers <timeout-seconds>
wait_for_workers() {
  local timeout="${1:-60}"
  local deadline=$((SECONDS + timeout))
  while (( SECONDS < deadline )); do
    if celery -A celery_app.app inspect ping --timeout 2 >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
  done
  echo "error: no worker answered 'inspect ping' within ${timeout}s" >&2
  return 1
}
