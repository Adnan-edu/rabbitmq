#!/usr/bin/env bash
# Generate a self-signed CA, a server certificate and a client certificate for
# RabbitMQ mutual TLS (chapter 5.10).
#
# DEMO ONLY. A real deployment uses your organisation's CA and a proper key
# management process; self-signed certs belong in a sandbox.
#
# Usage:
#   ./scripts/gen_certs.sh
#   CELERY_TLS=1 ./scripts/verify_setup.sh    # after mounting the certs
#
# Output: deploy/certs/{ca,server,client}.pem + {server,client}-key.pem
# The client key is what Celery uses via broker_use_ssl in config.py.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CERT_DIR="${CERT_DIR:-$PROJECT_DIR/deploy/certs}"
DAYS="${CERT_DAYS:-365}"
HOSTNAME_CN="${CERT_CN:-localhost}"

mkdir -p "$CERT_DIR"
cd "$CERT_DIR"

if [[ -f ca.pem && "${FORCE:-0}" != "1" ]]; then
  echo "Certificates already exist in $CERT_DIR (FORCE=1 to regenerate)"
  ls -1
  exit 0
fi

echo "==> CA"
openssl genrsa -out ca-key.pem 4096 >/dev/null 2>&1
openssl req -x509 -new -nodes -key ca-key.pem -sha256 -days "$DAYS" \
  -subj "/CN=celery-demo-ca" -out ca.pem >/dev/null 2>&1

echo "==> server certificate (CN=$HOSTNAME_CN)"
openssl genrsa -out server-key.pem 2048 >/dev/null 2>&1
openssl req -new -key server-key.pem -subj "/CN=$HOSTNAME_CN" -out server.csr >/dev/null 2>&1
cat > server.ext <<EOF
subjectAltName = DNS:$HOSTNAME_CN, DNS:rabbitmq, IP:127.0.0.1
extendedKeyUsage = serverAuth
EOF
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca-key.pem -CAcreateserial \
  -out server.pem -days "$DAYS" -sha256 -extfile server.ext >/dev/null 2>&1

echo "==> client certificate (Celery)"
openssl genrsa -out client-key.pem 2048 >/dev/null 2>&1
openssl req -new -key client-key.pem -subj "/CN=celery-client" -out client.csr >/dev/null 2>&1
cat > client.ext <<EOF
extendedKeyUsage = clientAuth
EOF
openssl x509 -req -in client.csr -CA ca.pem -CAkey ca-key.pem -CAcreateserial \
  -out client.pem -days "$DAYS" -sha256 -extfile client.ext >/dev/null 2>&1

rm -f ./*.csr ./*.ext

chmod 600 ./*-key.pem
ls -1

cat <<EOF

Done. Files in $CERT_DIR:
  ca.pem              - CA the server and client both trust
  server.pem/-key.pem - broker certificate (mount into the rabbitmq container)
  client.pem/-key.pem - Celery client certificate (broker_use_ssl)

To run with TLS:
  1. mount $CERT_DIR at /etc/rabbitmq/certs and use deploy/rabbitmq.conf.example
  2. export CELERY_TLS=1
  3. export TLS_CA_CERT=$CERT_DIR/ca.pem TLS_CLIENT_CERT=$CERT_DIR/client.pem \\
            TLS_CLIENT_KEY=$CERT_DIR/client-key.pem
  4. ./scripts/verify_setup.sh
EOF
