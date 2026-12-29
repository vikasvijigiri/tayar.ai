#!/usr/bin/env bash
set -Eeuo pipefail
mkdir -p qa-artifacts/native
rm -f qa-artifacts/native/{login.png,login.perfetto-trace,perfetto-summary.json,appium-summary.json,atf-summary.json,login-warm.perfetto-trace,perfetto-warm-summary.json,warm-motion-summary.json,warm-press-gfxinfo.txt,warm-scroll-gfxinfo.txt}
app="ai.tayar.adaptive"
overall=0
results="qa-artifacts/native/check-results.tsv"
printf 'check\texit_code\n' > "$results"

# Each independent audit retains its own fail-closed behavior. A failure in
# one audit must not erase diagnostic evidence from the remaining checks.
run_check() {
  local name="$1"
  shift
  set +e
  ( set -Eeuo pipefail; "$@" )
  local result=$?
  set -e
  printf '%s\t%s\n' "$name" "$result" >> "$results"
  if [[ "$result" -ne 0 ]]; then
    echo "Native audit $name failed (exit $result)." >&2
    overall=1
  fi
}

clean_app() {
  local cleared
  cleared="$(adb shell pm clear "$app" | tr -d '\r')"
  [[ "$cleared" == Success ]]
}

capture_visual() {
  clean_app
  adb shell monkey -p "$app" 1 >/dev/null
  sleep 5

  # Normalize emulator status-bar signals for future visual comparison.
  # This does not create or approve any reference image.
  restore_status_bar() {
    adb shell am broadcast -a com.android.systemui.demo -e command exit >/dev/null || true
    adb shell settings put global sysui_demo_allowed 0 || true
  }
  trap restore_status_bar EXIT
  adb shell settings put global sysui_demo_allowed 1
  adb shell am broadcast -a com.android.systemui.demo -e command enter >/dev/null
  adb shell am broadcast -a com.android.systemui.demo -e command clock -e hhmm 0900 >/dev/null
  adb shell am broadcast -a com.android.systemui.demo -e command battery -e level 100 -e plugged false >/dev/null
  adb shell am broadcast -a com.android.systemui.demo -e command network -e wifi show -e level 4 -e mobile hide >/dev/null
  adb shell am broadcast -a com.android.systemui.demo -e command notifications -e visible false >/dev/null
  sleep 1
  adb exec-out screencap -p > qa-artifacts/native/login.png
  test -s qa-artifacts/native/login.png
}

capture_perfetto() {
  # Capture clean process launch and a synthetic gesture, not actual user data.
  local remote_trace="/data/misc/perfetto-traces/tayar-audit.perfetto-trace"
  clean_app
  adb shell am force-stop "$app"
  adb shell rm -f "$remote_trace"
  adb shell 'perfetto --txt -c - -o /data/misc/perfetto-traces/tayar-audit.perfetto-trace' \
    < audits/native/login-trace.pbtxt >/dev/null &
  local trace_pid=$!
  trap "kill $trace_pid 2>/dev/null || true" EXIT
  sleep 1
  adb shell monkey -p "$app" 1 >/dev/null
  sleep 3
  adb shell input swipe 500 900 500 350 500
  wait "$trace_pid"
  adb pull "$remote_trace" qa-artifacts/native/login.perfetto-trace
  test -s qa-artifacts/native/login.perfetto-trace
  python3 audits/native/analyze-perfetto.py qa-artifacts/native/login.perfetto-trace qa-artifacts/native/perfetto-summary.json
}

capture_warm_motion() {
  clean_app
  adb shell monkey -p "$app" 1 >/dev/null
  sleep 7
  python3 audits/native/warm-login.py
}

run_appium() {
  clean_app
  adb shell monkey -p "$app" 1 >/dev/null
  sleep 5
  (cd audits/native/appium && exec env -u APPIUM_HOME ./node_modules/.bin/appium --address 127.0.0.1 --port 4723) > qa-artifacts/native/appium-server.log 2>&1 &
  local appium_pid=$!
  trap "kill $appium_pid 2>/dev/null || true" EXIT
  local ready=false
  for i in $(seq 1 60); do
    if curl -fsS http://127.0.0.1:4723/status >/dev/null; then ready=true; break; fi
    sleep 1
  done
  if [[ "$ready" != "true" ]]; then
    echo "Appium service did not become responsive." >&2
    exit 1
  fi
  python3 audits/native/appium-login.py
  cat qa-artifacts/native/appium-summary.json
}

run_check maestro bash .github/scripts/run-mobile-e2e.sh
# All native captures begin only after a successful, verified local app-data reset.
# If installation itself failed, there cannot be meaningful native evidence.
if ! adb shell pm path "$app" | grep -q '^package:'; then
  echo "Candidate APK not installed; remaining native checks cannot execute." >&2
  exit 1
fi
run_check visual_capture capture_visual
run_check perfetto capture_perfetto
run_check warm_motion capture_warm_motion
run_check atf bash audits/native/run-atf.sh
run_check appium run_appium
cat "$results"
exit "$overall"
