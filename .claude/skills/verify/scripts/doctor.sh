#!/usr/bin/env bash
# Read-only: is the instance on PORT ours, up, and worth driving? Usage: doctor.sh [PORT]
PORT="${1:-18000}"; CDP=$((PORT + 1000)); STATE="${TMPDIR:-/tmp}/uum-verify-$PORT"; ok=1
fail() { echo "FAIL $*"; ok=0; }
[ -d "$STATE" ] || { echo "FAIL no state dir $STATE: nothing launched on $PORT by launch.sh"; exit 1; }
for name in server chrome; do
  pid=$(cat "$STATE/$name.pid" 2>/dev/null)
  if kill -0 "$pid" 2>/dev/null; then echo "ok   $name pid $pid alive"; else fail "$name pid ${pid:-?} not running"; fi
done
owner=$(ss -ltnpH "sport = :$PORT" | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
[ "$owner" = "$(cat "$STATE/server.pid")" ] && echo "ok   port $PORT owned by our server" || fail "port $PORT owned by pid '${owner:-none}', not ours"
health=$(curl -s -m 5 "http://127.0.0.1:$PORT/health")
echo "$health" | grep -q '"status":"ok"' && echo "ok   /health $health" || fail "/health: ${health:-no answer}"
curl -s -m 2 "http://127.0.0.1:$CDP/json/version" | grep -q Browser && echo "ok   chrome CDP on $CDP" || fail "chrome CDP on $CDP"
echo "info build $(git -C "$(dirname "$0")" rev-parse --short HEAD) dirty=$(git -C "$(dirname "$0")" status --porcelain -- web_app.py src static templates | wc -l)"
echo "info evidence $(cat "$STATE/evidence_dir")"
[ "$ok" = 1 ] && echo "DOCTOR OK" || { echo "DOCTOR FAIL (see $STATE/server.log)"; exit 1; }
