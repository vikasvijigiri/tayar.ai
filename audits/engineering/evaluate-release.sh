#!/usr/bin/env bash
set -euo pipefail
evidence="${1:?Supply a verified release evidence JSON file}"
test -s "$evidence"
policy_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
opa_image="openpolicyagent/opa:1.10.1"
# Print reasons first, then fail the gate unless allow is true. The caller must
# authenticate provenance; this evaluator alone cannot prove a JSON file's origin.
docker run --rm -v "$policy_dir/policy.rego:/policy.rego:ro" -v "$(realpath "$evidence"):/evidence.json:ro" "$opa_image" eval --format pretty --data /policy.rego --input /evidence.json 'data.tayar.release.deny'
docker run --rm -v "$policy_dir/policy.rego:/policy.rego:ro" -v "$(realpath "$evidence"):/evidence.json:ro" "$opa_image" eval --fail --format pretty --data /policy.rego --input /evidence.json 'data.tayar.release.allow == true'
