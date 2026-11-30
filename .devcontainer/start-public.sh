#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
umask 077
mkdir -p .stocl

log=.stocl/codespaces-public.log
health_url=http://127.0.0.1:8766/healthz

public_is_ready() {
    curl -fsS --max-time 2 "$health_url" 2>/dev/null | .venv/bin/python -c '
import json
import sys

try:
    health = json.load(sys.stdin)
except ValueError:
    sys.exit(1)
sys.exit(not (isinstance(health, dict) and health.get("ok") is True and health.get("mode") == "public"))
'
}

# Serialize concurrent starts and release the lock when this launcher exits.
exec 9>.stocl/codespaces-public.lock
if ! flock -w 30 9; then
    printf 'Timed out waiting for the Stocl public launcher.\n' >&2
    exit 1
fi

if public_is_ready; then
    printf 'Stocl public service is already running on port 8766.\n'
    exit 0
fi

public_environment=(
    "PATH=$PATH"
    "CODESPACE_NAME=${CODESPACE_NAME:-}"
    "GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN=${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}"
    PORT=8766
)
if [[ -n "${STOCL_DATA_DIR:-}" ]]; then
    public_environment+=("STOCL_DATA_DIR=$STOCL_DATA_DIR")
fi

setsid -f env -i "${public_environment[@]}" .venv/bin/python -m uvicorn public_server:app \
    --host 0.0.0.0 --port 8766 --workers 1 --limit-concurrency 64 \
    --ws-max-size 4096 --ws-max-queue 4 \
    </dev/null >>"$log" 2>&1 9>&-

for attempt in {1..12}; do
    if public_is_ready; then
        printf 'Stocl public service is ready on port 8766. Log: %s\n' "$log"
        exit 0
    fi
    sleep 1
done

printf 'Stocl public startup failed. See %s.\n' "$log" >&2
exit 1
