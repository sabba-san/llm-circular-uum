#!/usr/bin/env bash
# Start an isolated LLM UUM instance plus a headless Chrome for driving it.
# Usage: launch.sh [PORT] [--live-llm]   (default PORT 18000; never 8000, that is the user's dev server)
# Prints: PORT, CDP port, STATE dir, EVIDENCE dir. Source-able line at the end: eval "$(launch.sh ...| tail -1)"
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
PORT=18000; LIVE=0
for a in "$@"; do case "$a" in --live-llm) LIVE=1 ;; *) PORT="$a" ;; esac; done
[ "$PORT" = 8000 ] && { echo "refusing port 8000: that is the user's own dev server" >&2; exit 2; }
CDP=$((PORT + 1000))
STATE="${TMPDIR:-/tmp}/uum-verify-$PORT"
for p in "$PORT" "$CDP"; do
  if ss -ltn "sport = :$p" | grep -q LISTEN; then echo "port $p already in use; pick another PORT or run cleanup.sh $PORT" >&2; exit 2; fi
done
[ -e "$STATE" ] && { echo "$STATE exists from an earlier run; run cleanup.sh $PORT first" >&2; exit 2; }
EVIDENCE="$ROOT/verify-out/$(date +%Y%m%d-%H%M%S)-$PORT"
mkdir -p "$STATE/chrome" "$EVIDENCE"
echo "$EVIDENCE" > "$STATE/evidence_dir"

cd "$ROOT"
# Empty env values win over .env (load_env only fills unset keys): offline extractive engine, no API quota spent.
LLM_ENV=(GEMINI_API_KEY= GROQ_API_KEY= OPENROUTER_API_KEY= OLLAMA_FALLBACK=0)
[ "$LIVE" = 1 ] && LLM_ENV=()
env "${LLM_ENV[@]}" USERS_DB_PATH="$STATE/users.db" \
  setsid ./venv/bin/python -m uvicorn web_app:app --host 127.0.0.1 --port "$PORT" \
  > "$STATE/server.log" 2>&1 &
echo $! > "$STATE/server.pid"

setsid google-chrome --headless=new --no-first-run --no-default-browser-check --disable-gpu \
  --remote-debugging-port="$CDP" --user-data-dir="$STATE/chrome" --window-size=1440,900 about:blank \
  > "$STATE/chrome.log" 2>&1 &
echo $! > "$STATE/chrome.pid"

for i in $(seq 1 90); do
  code=$(curl -s -m 2 -o "$STATE/health.json" -w '%{http_code}' "http://127.0.0.1:$PORT/health" || true)
  cdp=$(curl -s -m 1 -o /dev/null -w '%{http_code}' "http://127.0.0.1:$CDP/json/version" || true)
  [ "$code" = 200 ] && [ "$cdp" = 200 ] && break
  kill -0 "$(cat "$STATE/server.pid")" 2>/dev/null || { echo "server died; see $STATE/server.log" >&2; tail -20 "$STATE/server.log" >&2; exit 1; }
  sleep 1
done
[ "$code" = 200 ] || { echo "health never returned 200 (last $code); see $STATE/server.log" >&2; exit 1; }
[ "$cdp" = 200 ] || { echo "chrome CDP not up on $CDP; see $STATE/chrome.log" >&2; exit 1; }
echo "ready: app http://127.0.0.1:$PORT  cdp $CDP  state $STATE  evidence $EVIDENCE  llm=$([ $LIVE = 1 ] && echo live || echo offline)"
echo "PORT=$PORT CDP=$CDP STATE=$STATE EVIDENCE=$EVIDENCE"
