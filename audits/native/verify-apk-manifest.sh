#!/usr/bin/env bash
set -euo pipefail
apk="${1:?Pass an actual release APK}"
test -s "$apk"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
analyzer="$(command -v apkanalyzer || true)"
if [[ -z "$analyzer" ]]; then
  analyzer="$(find "${ANDROID_HOME:?ANDROID_HOME required}/cmdline-tools" -type f -name apkanalyzer | sort -V | tail -n 1)"
fi
test -x "$analyzer"
# Do not log the raw manifest, which may contain unrelated app metadata.
"$analyzer" manifest print "$apk" | python3 "$root/verify-apk-manifest.py"
