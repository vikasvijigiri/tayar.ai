#!/usr/bin/env bash
set -Eeuo pipefail
app="ai.tayar.adaptive"
test_apk="mobile/android/app/build/outputs/apk/androidTest/release/app-release-androidTest.apk"
artifact_dir="qa-artifacts/native"
mkdir -p "$artifact_dir"
rm -f "$artifact_dir/atf-summary.json"
test -s "$test_apk"
# This is the instrumentation APK built for the same installed release candidate, not a debug app.
[[ "$(adb shell pm clear "$app" | tr -d '\r')" == Success ]]
cleanup() {
  adb uninstall "$app.test" >/dev/null 2>&1 || true
  adb shell pm clear "$app" >/dev/null 2>&1 || true
}
trap cleanup EXIT
adb install -r -t "$test_apk"
adb shell am instrument -w -r -e class ai.tayar.adaptive.audit.LoginAccessibilityTest \
  "$app.test/androidx.test.runner.AndroidJUnitRunner" | tr -d '\r' | tee "$artifact_dir/atf-instrumentation.txt"
python3 audits/native/check-atf.py "$artifact_dir/atf-instrumentation.txt" "$artifact_dir/atf-summary.json"

