#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
apk=scan-input/app-release.apk
test -s "$apk"
image=opensecurity/mobile-security-framework-mobsf@sha256:1b45341273da0e3e520a979903b5c75a5814d165e31e3093fe20540ae70dec96
docker pull "$image"
digest="$(docker image inspect --format '{{index .RepoDigests 0}}' "$image")"
test -n "$digest"
echo "MobSF image: $digest"
export MOBSF_API_KEY="$(openssl rand -hex 32)"
echo "::add-mask::$MOBSF_API_KEY"
export MOBSF_URL=http://127.0.0.1:8000
tmp="$(mktemp -d)"
cleanup() { docker rm -f tayar-mobsf >/dev/null 2>&1 || true; rm -rf "$tmp"; }
trap cleanup EXIT
docker run -d --name tayar-mobsf -p 127.0.0.1:8000:8000 -e MOBSF_API_KEY "$digest" >/dev/null
ready=false
for i in $(seq 1 120); do
  if curl -fsS "$MOBSF_URL/" >/dev/null; then ready=true; break; fi
  sleep 2
done
test "$ready" = true
python3 -m venv "$tmp/venv"
"$tmp/venv/bin/pip" install 'requests>=2.32,<3' --quiet
"$tmp/venv/bin/python" audits/native/mobsf-scan.py "$apk" "$tmp/private-report.json"
mkdir -p qa-artifacts
"$tmp/venv/bin/python" - "$tmp/private-report.json" "$digest" "$apk" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
report = json.loads(Path(sys.argv[1]).read_text())
score = report.get("security_score")
if not isinstance(score, (int, float)) or isinstance(score, bool):
    raise SystemExit("MobSF did not return a numeric security score")
summary = {"scanner": "MobSF", "image": sys.argv[2],
           "apk_sha256": hashlib.sha256(Path(sys.argv[3]).read_bytes()).hexdigest(),
           "security_score": score}
# Keep only scanner-provided summary metrics in public artifacts; never expose code,
# detected secret values, detailed security findings, or the raw scanner report.
for key in ("total_trackers",):
    if isinstance(report.get(key), int):
        summary[key] = report[key]
Path("qa-artifacts/mobsf-summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary))
if not isinstance(report.get("high"), list):
    raise SystemExit("Missing MobSF high-risk findings field")
if report["high"]:
    # Only fixed section labels are safe to publish; never emit titles or descriptions.
    allowed = {"certificate", "network", "manifest", "code", "binary", "permissions", "secrets", "trackers", "files", "firebase"}
    sections = sorted({item.get("section") if item.get("section") in allowed else "other" for item in report["high"] if isinstance(item, dict)})
    summary["high_risk_sections"] = sections
    # Emit only recognized fixed diagnostic phrases, not arbitrary scanner text.
    labels = {"debug certificate": "debug_certificate", "debuggable": "debuggable", "allowbackup": "allow_backup", "allow backup": "allow_backup", "exported": "exported_component", "cleartext": "cleartext_traffic", "janus": "janus_signature", "v1 signature": "v1_signature", "task hijacking": "task_hijacking", "testonly": "test_only"}
    codes = sorted({code for item in report["high"] if isinstance(item, dict) for phrase, code in labels.items() if phrase in str(item.get("title", "")).lower()})
    summary["recognized_high_risk_codes"] = codes
    print(json.dumps({"recognized_high_risk_codes": codes}))
    Path("qa-artifacts/mobsf-summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps({"high_risk_sections": sections}))
    raise SystemExit("MobSF high-risk findings require review; not release-approved")
PY
