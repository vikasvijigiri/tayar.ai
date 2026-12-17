#!/usr/bin/env bash
set -euo pipefail
evidence="${1:?Supply a verified release evidence JSON file}"
test -s "$evidence"
docker run --rm -v "$PWD/audits/engineering/policy.rego:/policy.rego:ro" -v "$(realpath "$evidence"):/evidence.json:ro" openpolicyagent/opa:1.10.1 eval --fail --format pretty --data /policy.rego --input /evidence.json 'data.tayar.release.allow == true'
