#!/usr/bin/env bash
set -Eeuo pipefail

ARTIFACT_DIR="qa-artifacts"
APK_PATH="mobile/android/app/build/outputs/apk/release/app-release.apk"
mkdir -p "$ARTIFACT_DIR/maestro" "$ARTIFACT_DIR/maestro-debug"

# A successful emulator job must not imply an authenticated journey ran.
printf '{"smoke":"not_run","auth_validation":"not_run","authenticated_navigation":"not_run"}\n' > "$ARTIFACT_DIR/coverage-status.json"
if [[ -n "${TEST_PHONE:-}" && -z "${TEST_OTP:-}" ]] || [[ -z "${TEST_PHONE:-}" && -n "${TEST_OTP:-}" ]]; then
  echo "Both TEST_PHONE and TEST_OTP must be configured together." >&2
  exit 1
fi

capture_diagnostics() {
  local status=$?
  adb logcat -d -v time 2>/dev/null \
    | grep -E "FATAL EXCEPTION|AndroidRuntime|ReactNativeJS|tayar|system_server" \
    > "$ARTIFACT_DIR/android-crash-diagnostics.log" || true
  adb shell getprop > "$ARTIFACT_DIR/android-properties.txt" 2>&1 || true
  adb exec-out screencap -p > "$ARTIFACT_DIR/final-screen.png" 2>/dev/null || true
  if [[ $status -ne 0 ]]; then
    echo "Android UI regression failed (exit $status). Diagnostics were captured." \
      | tee -a "${GITHUB_STEP_SUMMARY:-/dev/stderr}"
  fi
  exit "$status"
}
trap capture_diagnostics EXIT

echo "Waiting for Android framework and package manager readiness..."
timeout 120 adb wait-for-device
ready=false
for attempt in $(seq 1 120); do
  boot_completed="$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)"
  if [[ "$boot_completed" == "1" ]] \
    && adb shell pm path android >/dev/null 2>&1 \
    && adb shell cmd package list packages >/dev/null 2>&1 \
    && adb shell cmd activity get-config >/dev/null 2>&1; then
    # Require framework services to remain responsive across a short stability window.
    sleep 10
    if adb shell pm path android >/dev/null 2>&1 \
      && adb shell cmd package list packages >/dev/null 2>&1 \
      && adb shell cmd activity get-config >/dev/null 2>&1; then
      ready=true
      break
    fi
  fi
  sleep 5
done
if [[ "$ready" != "true" ]]; then
  echo "Android framework/package/activity services did not remain healthy within 600 seconds." >&2
  exit 1
fi

test -s "$APK_PATH"
adb install -r "$APK_PATH"
adb shell monkey -p ai.tayar.adaptive 1 >/dev/null
sleep 5
adb shell pidof ai.tayar.adaptive >/dev/null

maestro test --test-output-dir="$ARTIFACT_DIR/maestro/smoke" --debug-output="$ARTIFACT_DIR/maestro-debug/smoke" --format junit --output "$ARTIFACT_DIR/smoke.xml" .maestro/smoke.yaml
printf '{"smoke":"passed","auth_validation":"not_run","authenticated_navigation":"not_run"}\n' > "$ARTIFACT_DIR/coverage-status.json"
maestro test --test-output-dir="$ARTIFACT_DIR/maestro/auth-validation" --debug-output="$ARTIFACT_DIR/maestro-debug/auth-validation" --format junit --output "$ARTIFACT_DIR/auth-validation.xml" .maestro/auth-validation.yaml
printf '{"smoke":"passed","auth_validation":"passed","authenticated_navigation":"not_run"}\n' > "$ARTIFACT_DIR/coverage-status.json"

if [[ -n "${TEST_PHONE:-}" && -n "${TEST_OTP:-}" ]]; then
  maestro test --test-output-dir="$ARTIFACT_DIR/maestro/authenticated-navigation" --debug-output="$ARTIFACT_DIR/maestro-debug/authenticated-navigation" --format junit --output "$ARTIFACT_DIR/authenticated-navigation.xml" \
    -e TEST_PHONE="$TEST_PHONE" -e TEST_OTP="$TEST_OTP" \
    .maestro/authenticated-navigation.yaml
  printf '{"smoke":"passed","auth_validation":"passed","authenticated_navigation":"passed"}\n' > "$ARTIFACT_DIR/coverage-status.json"
else
  echo "Authenticated journey skipped: configure TEST_PHONE and TEST_OTP using a dedicated non-production Firebase test project." \
    >> "${GITHUB_STEP_SUMMARY:-/dev/stderr}"
  if [[ "${REQUIRE_AUTHENTICATED_E2E:-false}" == "true" ]]; then
    echo "Release acceptance requires authenticated navigation." >&2
    exit 1
  fi
fi

