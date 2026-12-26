#!/usr/bin/env bash
# Own the isolated server lifecycle; never connect to an existing Redis instance.
set -euo pipefail
server="$(realpath "${1:?pass path to verified redis-server binary}")"
cli="$(dirname "$server")/redis-cli"
"$server" --version | grep -Eq 'v=8\.8\.6( |$)'
dir="$(mktemp -d)"
pid=""
cleanup() {
  if [[ -n "$pid" ]]; then
    kill "$pid" 2>/dev/null || true
    wait "$pid" 2>/dev/null || true
  fi
  rm -rf -- "$dir"
}
trap cleanup EXIT
port="$(python -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')"
"$server" --bind 127.0.0.1 --port "$port" --protected-mode yes --save "" \
  --appendonly no --dir "$dir" --logfile "$dir/redis.log" &
pid=$!
for _ in $(seq 1 100); do
  kill -0 "$pid" || { cat "$dir/redis.log"; exit 1; }
  if "$cli" -p "$port" ping 2>/dev/null | grep -qx PONG; then break; fi
  sleep 0.1
done
kill -0 "$pid"
"$cli" -p "$port" ping | grep -qx PONG
cd "$(dirname "$0")/../.."
TEST_REDIS_URL="redis://127.0.0.1:$port/15" PYTHONPATH=. python -m pytest -q \
  --junitxml="${REDIS_JUNIT_PATH:-redis-prototype-junit.xml}" \
  experiments/redis_coordination/test_integration.py tests/test_redis_coordination_prototype.py
