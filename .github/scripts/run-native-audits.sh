#!/usr/bin/env bash
set -Eeuo pipefail
bash .github/scripts/run-mobile-e2e.sh
mkdir -p qa-artifacts/native
# Only capture a clean unauthenticated screen; never upload an authenticated screenshot.
adb shell pm clear ai.tayar.adaptive >/dev/null
adb shell monkey -p ai.tayar.adaptive 1 >/dev/null
sleep 5
adb exec-out screencap -p > qa-artifacts/native/login.png
test -s qa-artifacts/native/login.png
# Perfetto system trace; contains only synthetic login-screen activity.
adb shell perfetto -o /data/misc/perfetto-traces/tayar-audit.perfetto-trace -t 5s sched freq idle am wm gfx view >/dev/null &
trace_pid=$!
sleep 1
adb shell input swipe 500 900 500 350 500
wait "$trace_pid"
adb pull /data/misc/perfetto-traces/tayar-audit.perfetto-trace qa-artifacts/native/login.perfetto-trace
test -s qa-artifacts/native/login.perfetto-trace
# Appium native session against the same installed APK.
 /tmp/tayar-appium/node_modules/.bin/appium --address 127.0.0.1 --port 4723 > qa-artifacts/native/appium-server.log 2>&1 &
appium_pid=$!
trap 'kill "$appium_pid" 2>/dev/null || true' EXIT
for i in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:4723/status >/dev/null; then break; fi
  sleep 1
done
python3 audits/native/appium-login.py
cat qa-artifacts/native/appium-summary.json
# Emit actual trace and screenshot evidence paths without claiming visual approval.
ls -l qa-artifacts/native/login.png qa-artifacts/native/login.perfetto-trace
