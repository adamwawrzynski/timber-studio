#!/usr/bin/env bash
# Starts the backend (uvicorn :8000) and the frontend (Vite :5173) together; Ctrl+C stops both.
# Usage: scripts/dev.sh        (scripted provider, no API key needed)
#        TIMBER_PROVIDER=anthropic ANTHROPIC_API_KEY=... scripts/dev.sh
#        TIMBER_PROVIDER=openai OPENAI_API_KEY=... [TIMBER_MODEL=gpt-4.1-mini] scripts/dev.sh
# Optional: TIMBER_VERIFY=off skips the verification gate; TIMBER_WARMUP=off skips the background CadQuery import.
# Open http://127.0.0.1:5173 — Vite proxies /api to the backend.
set -euo pipefail
cd "$(dirname "$0")/.."

API_PORT=8000   # fixed: the Vite proxy in web/vite.config.ts points at 127.0.0.1:8000
WEB_PORT="${WEB_PORT:-5173}"

[ -d web/node_modules ] || (cd web && pnpm install --frozen-lockfile)

pids=()
cleanup() { kill "${pids[@]}" 2>/dev/null || true; }
trap cleanup EXIT INT TERM

uv run uvicorn src.app:create_default_app --factory --reload --reload-dir src \
  --host 127.0.0.1 --port "$API_PORT" &
pids+=($!)

(cd web && exec pnpm exec vite --host 127.0.0.1 --port "$WEB_PORT") &
pids+=($!)

echo "backend  http://127.0.0.1:$API_PORT/api/health"
echo "frontend http://127.0.0.1:$WEB_PORT"
# Exit as soon as either process dies, so a crashed server is never left half-running (bash 3.2 has no `wait -n`).
while kill -0 "${pids[0]}" 2>/dev/null && kill -0 "${pids[1]}" 2>/dev/null; do sleep 1; done
