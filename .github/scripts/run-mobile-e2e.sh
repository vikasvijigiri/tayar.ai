#!/usr/bin/env bash
set -Eeuo pipefail

ARTIFACT_DIR="qa-artifacts"
APK_PATH="mobile/android/app/build/outputs/apk/release/app-release.apk"
mkdir -p "$ARTIFACT_DIR/maestro" "$ARTIFACT_DIR/maestro-debug"

# A successful emulator job must not imply an authenticated journey ran.
printf '{"smoke":"not_run","auth_validation":"not_run","authenticated_navigation":"not_run"}\n' > "$ARTIFACT_DIR/coverage-status.json"
require_auth="${REQUIRE_AUTHENTICATED_E2E:-false}"
private_dir=""
case "$require_auth" in
  true)
    if [[ "${AUTH_QA_CONFIG_VERIFIED:-false}" != "true" || -z "${TEST_PHONE:-}" || -z "${TEST_OTP:-}" ]]; then
      echo "Authenticated acceptance requires explicit verification of a dedicated non-production Firebase/backend configuration and both credentials." >&2
      exit 1
    fi
    private_dir="$(mktemp -d)"
    chmod 700 "$private_dir"
    ;;
  false)
    if [[ -n "${TEST_PHONE:-}" || -n "${TEST_OTP:-}" ]]; then
      echo "Refusing credentials without an explicitly requested authenticated acceptance run." >&2
      exit 1
    fi
    ;;
  *)
    echo "Invalid authenticated acceptance flag." >&2
    exit 1
    ;;
esac

capture_diagnostics() {
  local status=$?
  if [[ "$require_auth" == "true" ]]; then
    # Even after a failed auth attempt, logcat and final screen may contain
    # credentials or user data. Never copy those artifacts into the upload tree.
    rm -rf -- "$private_dir"
    rm -f "$ARTIFACT_DIR/final-screen.png" "$ARTIFACT_DIR/android-crash-diagnostics.log"
    if [[ "$(adb shell pm clear ai.tayar.adaptive 2>/dev/null | tr -d '\r')" == Success ]] \
      && adb shell monkey -p ai.tayar.adaptive 1 >/dev/null 2>&1; then
      sleep 5
      if ! adb exec-out screencap -p > "$ARTIFACT_DIR/final-screen.png" 2>/dev/null; then
        rm -f "$ARTIFACT_DIR/final-screen.png"
        status=1
      fi
    else
      echo "Could not reset app state; withholding final screenshot." >&2
      status=1
    fi
    # Clear historical test logs before native audits continue.
    adb logcat -c >/dev/null 2>&1 || true
  else
    adb logcat -d -v time 2>/dev/null \
      | grep -E "FATAL EXCEPTION|AndroidRuntime|ReactNativeJS|tayar|system_server" \
      > "$ARTIFACT_DIR/android-crash-diagnostics.log" || true
    adb exec-out screencap -p > "$ARTIFACT_DIR/final-screen.png" 2>/dev/null || true
  fi
  adb shell getprop > "$ARTIFACT_DIR/android-properties.txt" 2>&1 || true
  if [[ $status -ne 0 ]]; then
    echo "Android UI regression failed (exit $status). Only non-sensitive diagnostics may be retained." \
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

if [[ "$require_auth" == "true" ]]; then
  # Keep all raw Maestro output (screenshots, hierarchy dumps, stdout/JUnit)
  # outside the upload directory. Publish only a validated, stripped JUnit.
  if maestro test --test-output-dir="$private_dir/output" --debug-output="$private_dir/debug" \
      --format junit --output "$private_dir/authenticated-navigation.xml" \
      -e TEST_PHONE="$TEST_PHONE" -e TEST_OTP="$TEST_OTP" \
      .maestro/authenticated-navigation.yaml > "$private_dir/maestro.log" 2>&1; then
    maestro_status=0
  else
    maestro_status=$?
  fi
  if ! python3 audits/native/sanitize-auth-junit.py "$private_dir/authenticated-navigation.xml" \
      "$ARTIFACT_DIR/authenticated-navigation.xml" || [[ "$maestro_status" -ne 0 ]]; then
    echo "Authenticated journey did not pass; raw diagnostics withheld." >&2
    exit 1
  fi
  # Compare private, dedicated QA screenshots before the EXIT trap deletes them.
  # Only aggregate statuses are copied into the public artifact directory.
  build_sha="$(git rev-parse HEAD)"
  printf 'candidate_sha=%s\nbuild_sha=%s\n' "$build_sha" "$build_sha" > "$private_dir/provenance.txt"
  visual_flag=()
  if [[ "${REQUIRE_FULL_VISUAL:-false}" == "true" ]]; then visual_flag+=(--require-approved); fi
  node audits/engineering/visual-suite.mjs "$private_dir/output" "$private_dir/provenance.txt" "$private_dir/visual" "$ARTIFACT_DIR/authenticated-visual-summary.json" "${visual_flag[@]}"
  printf '{"smoke":"passed","auth_validation":"passed","authenticated_navigation":"passed"}\n' > "$ARTIFACT_DIR/coverage-status.json"
else
  echo "Authenticated journey skipped: configure dedicated non-production Firebase and backend settings, then request authenticated acceptance." \
    >> "${GITHUB_STEP_SUMMARY:-/dev/stderr}"
fi
