#!/usr/bin/env bash
# Build the three services from local source, send through them, tear down.
# KEEP=1 leaves the stack running for debugging.
set -euo pipefail
cd "$(dirname "$0")"

# The quick start stack, plus the fake provider. A separate project name, ports
# and image names, so that a running quick start and its data are left alone.
export COMPOSE_FILE="$(cd .. && pwd)/docker-compose.yml:$(pwd)/compose.yml"
export COMPOSE_PROJECT_NAME=notifyone-e2e IMAGE_PREFIX=notifyone-e2e
export GATEWAY_PORT=19401 CORE_PORT=19402 HANDLER_PORT=19403 MAILPIT_PORT=19425
export CA_BUNDLE="${CA_BUNDLE:-${E2E_CA_BUNDLE:-}}"
SERVICES="gateway core handler fake-provider mailpit"

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then docker compose logs --tail=60 moto-init $SERVICES; fi
  if [ -z "${KEEP:-}" ]; then docker compose down -v --remove-orphans >/dev/null 2>&1; fi
  exit "$status"
}
trap cleanup EXIT

docker compose down -v --remove-orphans >/dev/null 2>&1
docker compose build moto-init samples $SERVICES
docker compose up -d $SERVICES
python3 test_send.py
