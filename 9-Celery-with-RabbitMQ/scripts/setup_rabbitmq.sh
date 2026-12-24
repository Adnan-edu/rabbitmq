#!/usr/bin/env bash
# Create a least-privilege vhost and user for Celery (chapters 5.6, 5.10).
#
# The chapters 1-8 defaults (guest@/ on localhost:5672) are left untouched, so
# switching is opt-in:
#
#   ./scripts/setup_rabbitmq.sh
#   RABBITMQ_VHOST=celery_vhost RABBITMQ_USER=celery_user \
#     RABBITMQ_PASSWORD=... ./scripts/verify_setup.sh
#
# Environment:
#   RABBITMQ_CONTAINER      - docker container name (default: rabbitmq)
#   CELERY_VHOST            - vhost to create (default: celery_vhost)
#   CELERY_USER             - user to create (default: celery_user)
#   CELERY_USER_PASSWORD    - password; generated and printed when unset
#   CELERY_MONITORING_TAG   - "1" to add the monitoring tag (Flower only)
#
# Notes:
#   * permissions are scoped to the vhost: ".*" here means "every resource in
#     celery_vhost", not "every vhost".
#   * a policy applies the dead-letter exchange as a safety net for queues that
#     were declared outside Celery (the DLX arguments in routing.py already do
#     this for our own queues).
#   * RabbitMQ has no general-purpose audit-log plugin; broker logs plus the
#     rabbitmq_event_exchange plugin are what you get (errata E14).

set -euo pipefail

CONTAINER="${RABBITMQ_CONTAINER:-rabbitmq}"
VHOST="${CELERY_VHOST:-celery_vhost}"
USER="${CELERY_USER:-celery_user}"
PASSWORD="${CELERY_USER_PASSWORD:-}"
DLX_EXCHANGE="${CELERY_DLX_EXCHANGE:-celery.dlx}"

if ! docker ps --format '{{.Names}}' | grep -qx "$CONTAINER"; then
  echo "error: container '$CONTAINER' is not running (start it with docker compose up -d)" >&2
  exit 1
fi

# Never fall back to guest/guest: the whole point of this script is least
# privilege. A generated password is printed once.
if [[ -z "$PASSWORD" ]]; then
  PASSWORD="$(python -c 'import secrets; print(secrets.token_urlsafe(24))')"
  GENERATED=1
else
  GENERATED=0
fi

# Run as the rabbitmq user: root-owned files in /var/lib/rabbitmq (notably
# .erlang.cookie) make the broker fail with eacces on a fresh container.
rctl() { docker exec -u rabbitmq "$CONTAINER" rabbitmqctl "$@"; }

echo "==> vhost '$VHOST'"
rctl add_vhost "$VHOST" 2>/dev/null || echo "    (already exists)"

echo "==> user '$USER'"
if rctl add_user "$USER" "$PASSWORD" 2>/dev/null; then
  echo "    created"
else
  echo "    exists - resetting password"
  rctl change_password "$USER" "$PASSWORD" >/dev/null
fi

echo "==> permissions scoped to '$VHOST'"
rctl set_permissions -p "$VHOST" "$USER" ".*" ".*" ".*" >/dev/null
rctl list_permissions -p "$VHOST"

if [[ "${CELERY_MONITORING_TAG:-0}" == "1" ]]; then
  echo "==> monitoring tag (needed by Flower when it uses this user)"
  rctl set_user_tags "$USER" monitoring >/dev/null
fi

echo "==> DLX safety-net policy on '$VHOST'"
rctl set_policy -p "$VHOST" celery-dlx-fallback ".*" \
  "{\"dead-letter-exchange\":\"$DLX_EXCHANGE\"}" --apply-to queues 2>/dev/null \
  || echo "    (exchange '$DLX_EXCHANGE' must exist before the policy can bind)"

cat <<EOF

Done. Use it with:

  export RABBITMQ_VHOST=$VHOST
  export RABBITMQ_USER=$USER
  export RABBITMQ_PASSWORD='$PASSWORD'
  ./scripts/verify_setup.sh

Management UI: http://localhost:15672 (vhost: $VHOST)
EOF

if [[ "$GENERATED" == "1" ]]; then
  echo
  echo "NOTE: the password above was generated for this run. Store it in your"
  echo "      secret manager - it is not written to disk by this script."
fi
