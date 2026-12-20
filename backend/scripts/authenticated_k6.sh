#!/usr/bin/env bash
set -euo pipefail
# No command-line destination, externally supplied token or credentials.
cd "$(dirname "$0")/.."
output="$PWD/authenticated-k6-evidence"
mkdir -p "$output"
python -m scripts.authenticated_k6_server > "$output/local-server.log" 2>&1 &
server_pid=$!
cleanup() {
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
}
trap cleanup EXIT
ready=0
for _ in {1..40}; do
    if ! kill -0 "$server_pid" 2>/dev/null; then
        echo 'Local test server stopped before readiness (no benchmark executed)' >&2
        exit 1
    fi
    if curl --noproxy '*' --silent --fail --max-time 2 http://127.0.0.1:8178/health/ready > /dev/null; then
        ready=1
        break
    fi
    sleep 1
done
[[ "$ready" == 1 ]] || { echo 'Local Firestore backend failed readiness' >&2; exit 1; }
# Docker host networking is used solely for the fixed loopback Auth and FastAPI ports.
# No secrets or environment forwarding; only an explicit local-only harness flag.
docker run --rm --network host --user "$(id -u):$(id -g)" \
  --env QA_PERF_LOCAL_ONLY=1 \
  --mount "type=bind,source=$(realpath ../audits/engineering),destination=/audit,readonly" \
  --mount "type=bind,source=$output,destination=/out" \
  grafana/k6:1.4.2@sha256:3656673de3f30424e8ebcfa46acd9558d83b6a43612d0f668ffeac953950c6c7 \
  run --summary-export /out/k6-authenticated-summary.json /audit/k6-authenticated.js
