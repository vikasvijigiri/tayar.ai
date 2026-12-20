#!/usr/bin/env bash
# Retry only observed transient Maven rate limits, never test/compiler failures.
set -euo pipefail
log="$(mktemp)"
trap 'rm -f "$log"' EXIT
for attempt in 1 2 3; do
  set +e
  "$@" 2>&1 | tee "$log"
  status=${PIPESTATUS[0]}
  set -e
  if [[ "$status" == 0 ]]; then exit 0; fi
  if [[ "$attempt" == 3 ]] || ! grep -Eq 'Received status code 429 from server|HTTP[^[:alnum:]]+429' "$log"; then
    exit "$status"
  fi
  sleep "$((attempt * 60))"
done
