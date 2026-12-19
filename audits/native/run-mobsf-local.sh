#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
rm -f qa-artifacts/mobsf-summary.json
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
"$tmp/venv/bin/python" audits/native/mobsf_summary.py \
  "$tmp/private-report.json" "$digest" "$apk" qa-artifacts/mobsf-summary.json
