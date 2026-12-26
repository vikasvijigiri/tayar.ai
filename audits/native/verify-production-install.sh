#!/usr/bin/env bash
# Validate launch/relaunch of the exact downloaded signed APK on a fresh emulator.
# No account credentials or network-backed learner actions are used.
set -Eeuo pipefail

apk="${1:?Pass independently verified APK}"
evidence="${2:?Pass production provenance JSON}"
if [[ -n "${TEST_PHONE:-}" || -n "${TEST_OTP:-}" ]]; then
  echo "Refusing authentication credentials for production artifact smoke." >&2
  exit 1
fi
python3 - "$apk" "$evidence" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
apk, evidence = map(Path, sys.argv[1:])
report = json.loads(evidence.read_text())
with apk.open("rb") as stream:
    digest = hashlib.file_digest(stream, "sha256").hexdigest()
if (report.get("artifact_verification") != "passed"
    or report.get("signing_persistent") is not True
    or report.get("package_id") != "ai.tayar.adaptive"
    or report.get("device_acceptance") != "not_run"
    or report.get("apk_sha256") != digest):
    raise SystemExit("Refusing device install: production artifact evidence mismatch.")
PY

package=ai.tayar.adaptive
timeout 120 adb wait-for-device
ready=false
for _ in $(seq 1 120); do
  if [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" == "1" ]] &&
     adb shell pm path android >/dev/null 2>&1 &&
     adb shell cmd package list packages >/dev/null 2>&1; then
    ready=true
    break
  fi
  sleep 5
done
[[ "$ready" == "true" ]]
[[ "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" == "35" ]]
[[ "$(adb shell getprop ro.product.cpu.abi | tr -d '\r')" == "x86_64" ]]
# Never replace an existing app and report a fresh install.
if adb shell pm path "$package" 2>/dev/null | grep -q '^package:'; then
  echo "Expected an empty emulator, but package already exists." >&2
  exit 1
fi

adb install "$apk"
adb shell pm path "$package" | grep '^package:'
launch_and_check() {
  adb shell monkey -p "$package" 1 >/dev/null
  for _ in $(seq 1 10); do
    if adb shell pidof "$package" >/dev/null 2>&1; then
      sleep 5
      adb shell pidof "$package" >/dev/null
      return
    fi
    sleep 3
  done
  echo "Production candidate process did not remain alive." >&2
  return 1
}
launch_and_check
adb shell am force-stop "$package"
launch_and_check

python3 - "$evidence" <<'PY'
import json
import sys
from pathlib import Path
path = Path(sys.argv[1])
report = json.loads(path.read_text())
report["device_acceptance"] = "fresh_install_launch_relaunch_passed"
report["device"] = {"kind": "hosted_emulator", "api_level": 35, "abi": "x86_64"}
# No previous release or hosted auth credentials has been tested here.
path.write_text(json.dumps(report, indent=2) + "\n")
PY
echo "Exact production artifact was installed, launched and relaunched on a fresh Android 35 x86_64 emulator."
