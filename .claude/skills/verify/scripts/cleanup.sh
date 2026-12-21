#!/usr/bin/env bash
# Stop only what launch.sh started on PORT and delete its scratch state. Evidence in verify-out/ is kept.
PORT="${1:-18000}"; STATE="${TMPDIR:-/tmp}/uum-verify-$PORT"
[ -d "$STATE" ] || { echo "nothing to clean for $PORT"; exit 0; }
for name in chrome server; do
  pid=$(cat "$STATE/$name.pid" 2>/dev/null) || continue
  # setsid made each its own process group: kill the group (uvicorn workers, chrome renderers), not by name.
  kill -TERM -- "-$pid" 2>/dev/null
  for i in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
  kill -KILL -- "-$pid" 2>/dev/null
done
evidence=$(cat "$STATE/evidence_dir" 2>/dev/null)
[ -n "$evidence" ] && [ -f "$STATE/server.log" ] && cp "$STATE/server.log" "$evidence/server.log"
rm -rf "$STATE"
echo "cleaned $PORT; evidence kept at ${evidence:-?}"
