#!/usr/bin/env bash
# Build the three services from local source, send through them, tear down.
# KEEP=1 leaves the stack running for debugging.
set -euo pipefail
cd "$(dirname "$0")"

cleanup() {
  status=$?
  if [ "$status" -ne 0 ]; then docker compose logs --tail=60 gateway core handler fake-provider; fi
  if [ -z "${KEEP:-}" ]; then docker compose down -v --remove-orphans >/dev/null 2>&1; fi
  exit "$status"
}
trap cleanup EXIT

docker compose down -v --remove-orphans >/dev/null 2>&1
docker compose build
docker compose up -d
python3 test_send.py
