#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
umask 077
mkdir -p .stocl

health_url=http://127.0.0.1:8765/healthz
if curl -fsS --max-time 2 "$health_url" >/dev/null 2>&1; then
    exit 0
fi

# Keep the server alive after the devcontainer lifecycle shell exits.
setsid -f env PORT=8765 .venv/bin/python -m uvicorn server:app \
    --host 0.0.0.0 --port 8765 --workers 1 \
    </dev/null >>.stocl/codespaces.log 2>&1

for attempt in {1..12}; do
    if curl -fsS --max-time 2 "$health_url" >/dev/null 2>&1; then
        printf 'Stocl is ready on port 8765. Log: .stocl/codespaces.log\n'
        exit 0
    fi
    sleep 1
done

printf 'Stocl startup failed. See .stocl/codespaces.log.\n' >&2
exit 1
