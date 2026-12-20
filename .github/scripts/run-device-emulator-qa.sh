#!/usr/bin/env bash
# Called only inside the local demo Firebase emulator suite on a hosted runner.
set -euo pipefail
cd "${GITHUB_WORKSPACE:?}"
export APP_ENVIRONMENT=qa-device-emulator
export FIREBASE_PROJECT_ID=demo-tayar-device
export GCLOUD_PROJECT=demo-tayar-device
export DATA_BACKEND=firestore FIREBASE_AUTH_ENABLED=true ENABLE_ATTEMPT_PREVIEW=false LEARNER_SERVICES_ENABLED=false
test "${FIREBASE_AUTH_EMULATOR_HOST:?}" = 127.0.0.1:9099
test "${FIRESTORE_EMULATOR_HOST:?}" = 127.0.0.1:8080
export NO_PROXY=127.0.0.1,localhost,10.0.2.2 no_proxy=127.0.0.1,localhost,10.0.2.2
apk="${RUNNER_TEMP:?}/tayar-device-qa/mobile/android/app/build/outputs/apk/release/app-release.apk"
evidence="$GITHUB_WORKSPACE/qa-device-evidence"
mkdir -p "$evidence"
private="$(mktemp -d)"
backend_pid=""
stage=preflight
cleanup() {
  local rc=$?
  trap - EXIT
  if [[ -n "$backend_pid" ]]; then kill "$backend_pid" 2>/dev/null || true; wait "$backend_pid" 2>/dev/null || true; fi
  rm -rf -- "$private"
  if (( rc != 0 )); then
    printf '%s\n' "$stage" > "$evidence/failed-stage.txt"
    echo "::error::Device emulator QA failed at $stage (private logs and synthetic verification code withheld)"
  fi
  exit "$rc"
}
trap cleanup EXIT
test -s "$apk"
test "$(apkanalyzer manifest application-id "$apk")" = ai.tayar.adaptive.qa
# Check the actual packaged manifest; the production validator remains strict
# and must never be invoked on, or weakened for, this disposable QA variant.
apkanalyzer manifest print "$apk" > "$private/manifest.xml"
python3 - "$private/manifest.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
a = "{http://schemas.android.com/apk/res/android}"
app = root.find("application")
assert root.get("package") == "ai.tayar.adaptive.qa"
assert app is not None and app.get(a+"allowBackup") == "false"
assert app.get(a+"debuggable", "false") == "false"
assert app.get(a+"usesCleartextTraffic", "false") == "false"
assert app.get(a+"networkSecurityConfig") == "@xml/qa_device_network_security" or (
    # apkanalyzer versions may render the resource as an integer ID.
    app.get(a+"networkSecurityConfig", "").startswith("@0x")
)
for denied in ("SYSTEM_ALERT_WINDOW", "READ_EXTERNAL_STORAGE", "WRITE_EXTERNAL_STORAGE"):
    assert all(p.get(a+"name") != "android.permission."+denied for p in root.findall("uses-permission"))
PY
# Independent inspection of the packaged XML resource catches any accidental
# enlargement of the narrowly scoped emulator HTTP policy by manifest merging.
apkanalyzer resources xml --file /res/xml/qa_device_network_security.xml "$apk" > "$private/network.xml"
python3 - "$private/network.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET
node = ET.parse(sys.argv[1]).getroot()
assert node.tag == "network-security-config" and not node.attrib
assert len(node) == 2
base, domain = node
assert base.tag == "base-config" and base.attrib == {"cleartextTrafficPermitted": "false"} and len(base) == 0
assert domain.tag == "domain-config" and domain.attrib == {"cleartextTrafficPermitted": "true"} and len(domain) == 1
assert domain[0].tag == "domain" and domain[0].attrib == {"includeSubdomains": "false"} and domain[0].text.strip() == "10.0.2.2"
PY
stage=backend_readiness
(
  cd backend
  exec python -m scripts.qa_device_emulator_backend serve
) > "$private/backend.log" 2>&1 &
backend_pid=$!
ready=false
for i in $(seq 1 40); do
  kill -0 "$backend_pid"
  if curl --noproxy '*' --silent --fail --max-time 3 http://127.0.0.1:8001/health/ready > "$private/ready.json"; then
    ready=true
    break
  fi
  sleep 1
done
test "$ready" = true
curl --noproxy '*' --silent --fail --max-time 3 http://127.0.0.1:8001/v1/config > "$private/config.json"
python3 - "$private/config.json" "$private/ready.json" <<'PY'
import json
import sys
with open(sys.argv[1]) as f:
    config = json.load(f)
with open(sys.argv[2]) as f:
    ready = json.load(f)
assert config["firebase_project_id"] == "demo-tayar-device" and config["data_backend"] == "firestore"
assert config["ai_enabled"] is False and config["learner_services_enabled"] is False
assert ready["status"] == "ready" and ready["dependencies"]["firestore"] == "connected"
PY
stage=install
adb shell pm path ai.tayar.adaptive | grep -q '^package:' && { echo "::error::Production application present on the QA device"; exit 1; }
adb install "$apk" > "$private/install.log"
adb shell pm path ai.tayar.adaptive.qa | grep -q '^package:'
python3 .github/scripts/prepare-device-emulator-qa.py split-flow .maestro/authenticated-navigation.yaml "$private/flows"
stage=request_otp
# Never publish raw Maestro logs, screenshots, or JUnit; they contain a
# disposable phone verification code. Sanitize actual execution records.
maestro test -e TEST_PHONE=6000000000 --format junit --output "$private/request.xml" --debug-output "$private/request-debug" --test-output-dir "$private/request-output" "$private/flows/request-otp.yaml" > "$private/request.log" 2>&1
python3 audits/native/sanitize-auth-junit.py "$private/request.xml" "$evidence/maestro-request.xml"
stage=retrieve_otp
otp="$(python3 .github/scripts/prepare-device-emulator-qa.py otp)"
printf '::add-mask::%s\n' "$otp"
stage=authenticated_navigation
maestro test -e TEST_OTP="$otp" --format junit --output "$private/journey.xml" --debug-output "$private/journey-debug" --test-output-dir "$private/journey-output" "$private/flows/verify-and-navigate.yaml" > "$private/journey.log" 2>&1
unset otp
python3 audits/native/sanitize-auth-junit.py "$private/journey.xml" "$evidence/maestro-journey.xml"
stage=persisted_acceptance
(
  cd backend
  python -m scripts.qa_device_emulator_backend verify --output "$evidence/persisted-journey.json"
)
# Neither emulator approval nor these sanitized results count as cloud,
# production signing, Play Billing, real SMS, or physical-device acceptance.
echo "Native Firebase phone emulator journey and backend persistence verified."
