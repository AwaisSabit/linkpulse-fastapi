#!/usr/bin/env bash
# Example LinkPulse API calls. Start the server first:
#   uvicorn app.main:app --port 8000
# If LINKPULSE_API_KEY is set on the server, export it here too and the
# write calls below will send it as X-API-Key.
set -euo pipefail

BASE="${LINKPULSE_BASE:-http://127.0.0.1:8000}"
AUTH=()
if [ -n "${LINKPULSE_API_KEY:-}" ]; then
  AUTH=(-H "X-API-Key: ${LINKPULSE_API_KEY}")
fi

echo "== Health =="
curl -s "$BASE/health"; echo

echo "== Create a monitor =="
curl -s -X POST "$BASE/monitors" "${AUTH[@]}" \
  -H "Content-Type: application/json" \
  -d '{"name":"Example homepage","url":"https://example.com/","tags":["demo"]}'; echo

echo "== List monitors =="
curl -s "$BASE/monitors"; echo

echo "== Check monitor 1 now =="
curl -s -X POST "$BASE/monitors/1/check" "${AUTH[@]}"; echo

echo "== Check all enabled monitors (call this from cron) =="
curl -s -X POST "$BASE/monitors/check-all" "${AUTH[@]}"; echo

echo "== History for monitor 1 =="
curl -s "$BASE/monitors/1/checks?limit=10"; echo

echo "== Stats for monitor 1, last 7 days =="
curl -s "$BASE/monitors/1/stats?window=7d"; echo

echo "== Overall status =="
curl -s "$BASE/status"; echo

echo "== Open incidents =="
curl -s "$BASE/incidents?state=open"; echo
