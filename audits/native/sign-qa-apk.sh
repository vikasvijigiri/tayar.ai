#!/usr/bin/env bash
# Sign the app and optional Android instrumentation APK with the SAME QA key.
# Never use or change the persistent production / distribution signing identity.
set +x
set -Eeuo pipefail
umask 077
rm -f qa-artifacts/qa-signing-provenance.json
if (( $# < 1 || $# > 2 )); then
  echo "Usage: sign-qa-apk.sh <app APK> [instrumentation APK]" >&2
  exit 2
fi
for apk in "$@"; do
  if [[ ! -f "$apk" || ! -s "$apk" ]]; then
    echo "Missing or empty QA APK: $apk" >&2
    find mobile/android/app/build/outputs/apk -name "*.apk" -print 2>/dev/null || true
    exit 1
  fi
done
if (( $# == 2 )) && [[ "$1" -ef "$2" ]]; then
  echo "Application and instrumentation APKs must be distinct" >&2
  exit 2
fi

case "${REQUIRE_AUTHENTICATED_E2E:-false}" in
  true|false) ;;
  *) echo "Invalid REQUIRE_AUTHENTICATED_E2E" >&2; exit 2 ;;
esac

# The ordinary emulator run uses no persistent credentials. A manually
# requested staging auth run requires its own approved, registered QA signing
# key and independently verified non-production client configuration.
required=(QA_ANDROID_KEYSTORE_BASE64 QA_ANDROID_KEYSTORE_PASSWORD QA_ANDROID_KEY_ALIAS QA_ANDROID_KEY_PASSWORD)
configured=0
for name in "${required[@]}"; do
  if [[ -n "${!name:-}" ]]; then ((configured+=1)); fi
done
if [[ "${REQUIRE_AUTHENTICATED_E2E:-false}" == true ]]; then
  if [[ "${AUTH_QA_CONFIG_VERIFIED:-false}" != true || "$configured" != 4 ]]; then
    echo "Authenticated acceptance requires verified staging Firebase config and all four dedicated QA signing secrets" >&2
    exit 1
  fi
  mode=dedicated_staging
else
  if (( configured != 0 )); then
    echo "Ordinary smoke builds must never receive persistent QA signing credentials" >&2
    exit 1
  fi
  mode=ephemeral
fi

: "${ANDROID_HOME:?ANDROID_HOME is required}"
apksigner="$(find -L "$ANDROID_HOME/build-tools" -type f -name apksigner | sort -V | tail -n 1)"
if [[ ! -x "$apksigner" ]]; then
  echo "No executable apksigner in Android SDK build-tools" >&2
  exit 1
fi
"$apksigner" version
tmp="$(mktemp -d)"
cleanup() { rm -rf -- "$tmp"; unset TAYAR_QA_STORE_PASS TAYAR_QA_KEY_PASS; }
trap cleanup EXIT
keystore="$tmp/qa-signing.p12"
if [[ "$mode" == dedicated_staging ]]; then
  printf '%s' "$QA_ANDROID_KEYSTORE_BASE64" | base64 --decode > "$keystore"
  alias="$QA_ANDROID_KEY_ALIAS"
  export TAYAR_QA_STORE_PASS="$QA_ANDROID_KEYSTORE_PASSWORD"
  export TAYAR_QA_KEY_PASS="$QA_ANDROID_KEY_PASSWORD"
  # Do not propagate the base64 keystore or original secret vars to children.
  unset QA_ANDROID_KEYSTORE_BASE64 QA_ANDROID_KEYSTORE_PASSWORD QA_ANDROID_KEY_ALIAS QA_ANDROID_KEY_PASSWORD
else
  export TAYAR_QA_STORE_PASS="$(openssl rand -hex 32)"
  export TAYAR_QA_KEY_PASS="$TAYAR_QA_STORE_PASS"
  if [[ "${GITHUB_ACTIONS:-}" == true ]]; then
    printf '::add-mask::%s\n' "$TAYAR_QA_STORE_PASS"
  fi
  alias=tayar-ci-candidate
  keytool -genkeypair -noprompt -storetype PKCS12 -keystore "$keystore" \
    -storepass:env TAYAR_QA_STORE_PASS -keypass:env TAYAR_QA_KEY_PASS -alias "$alias" \
    -keyalg RSA -keysize 3072 -validity 30 \
    -dname "CN=Tayar.ai QA Candidate, OU=CI, O=Tayar.ai" >/dev/null 2>&1 || { echo "Ephemeral QA key generation failed" >&2; exit 1; }
fi
if [[ ! -s "$keystore" ]]; then echo "QA keystore missing or empty" >&2; exit 1; fi

if ! keytool -exportcert -keystore "$keystore" -alias "$alias" -storepass:env TAYAR_QA_STORE_PASS -file "$tmp/qa-cert.der" >/dev/null 2>&1 || [[ ! -s "$tmp/qa-cert.der" ]]; then
  echo "Cannot export QA keystore certificate" >&2
  exit 1
fi
expected_fingerprint="$(sha256sum "$tmp/qa-cert.der" | cut -d " " -f 1)"
fingerprint=""
for apk in "$@"; do
  if ! "$apksigner" sign --ks "$keystore" --ks-key-alias "$alias" \
    --ks-pass env:TAYAR_QA_STORE_PASS --key-pass env:TAYAR_QA_KEY_PASS \
    --v1-signing-enabled false --v2-signing-enabled true \
    --v3-signing-enabled true --v4-signing-enabled false "$apk" >/dev/null 2>&1; then
    echo "QA APK signing failed" >&2
    exit 1
  fi
  # Verify all APKs use exactly one non-debug certificate and modern signing.
  # Do not log the entire signer report (contains potentially private metadata).
  if ! report="$("$apksigner" verify --verbose --print-certs "$apk" 2>/dev/null)"; then
    echo "QA APK signature verification failed" >&2
    exit 1
  fi
  if ! grep -Fq 'Verified using v1 scheme (JAR signing): false' <<<"$report"; then
    echo "Required signature scheme check failed: Verified using v1 scheme (JAR signing): false" >&2
    printf '%s\n' "$report" | grep '^Verified using ' || true
    exit 1
  fi
  # Modern SDK verification may prefer v3 and report v2 as unused.
  # Independently verify the APK on the v2-only Android API 27 range.
  if ! v2_report="$("$apksigner" verify --min-sdk-version 27 --max-sdk-version 27 --verbose --print-certs "$apk" 2>/dev/null)"; then
    echo "Independent API 27 signature verification failed" >&2
    exit 1
  fi
  if ! grep -Fq 'Verified using v2 scheme (APK Signature Scheme v2): true' <<<"$v2_report"; then
    echo "Required signature scheme check failed: Verified using v2 scheme (APK Signature Scheme v2): true" >&2
    printf '%s\n' "$report" | grep '^Verified using ' || true
    exit 1
  fi
  if ! grep -Fq 'Verified using v3 scheme (APK Signature Scheme v3): true' <<<"$report"; then
    echo "Required signature scheme check failed: Verified using v3 scheme (APK Signature Scheme v3): true" >&2
    printf '%s\n' "$report" | grep '^Verified using ' || true
    exit 1
  fi
  if grep -Eiq 'certificate DN:.*CN=Android Debug|certificate DN:.*O=Android.*C=US' <<<"$report"; then
    echo "Debug certificate is not permitted on QA candidates" >&2
    exit 1
  fi
  # SDK releases can label a single signer without a numeric index.
  extract_fingerprints() {
    python3 -c 'import re,sys; data=sys.stdin.read(); pattern=r"(?im)^\s*(?:V[23](?:\.\d+)?\s+)?Signer(?:\s*#\d+)?\s*:?\s+certificate\s+SHA[- ]?256(?:\s+(?:digest|fingerprint))?\s*:\s*([0-9a-f:]{64,95})\s*$"; print("\n".join(x.replace(":", "").lower() for x in re.findall(pattern,data)),end="")'
  }
  mapfile -t certs < <(extract_fingerprints <<<"$report")
  if (( ${#certs[@]} != 1 )) || [[ ! "${certs[0]}" =~ ^[a-fA-F0-9]{64}$ ]]; then
    echo "Expected exactly one valid SHA-256 QA signer fingerprint" >&2
    printf '%s\n' "$report" | python3 -c 'import sys,re; print("\n".join(re.sub(r"(?i)[0-9a-f:]{16,}","[redacted]",line.split(":",1)[0]) for line in sys.stdin if "certificate" in line.lower() or "signer" in line.lower()))' >&2
    exit 1
  fi
  current="${certs[0],,}"
  if [[ "$current" != "$expected_fingerprint" ]]; then
    echo "APK signer differs from QA keystore certificate" >&2
    exit 1
  fi
  mapfile -t v2_certs < <(extract_fingerprints <<<"$v2_report")
  if (( ${#v2_certs[@]} != 1 )) || [[ "${v2_certs[0],,}" != "$current" ]]; then
    echo "V2 and V3 signer fingerprints differ" >&2
    exit 1
  fi
  if [[ -n "$fingerprint" && "$current" != "$fingerprint" ]]; then
    echo "App and instrumentation APK signing fingerprints differ" >&2
    exit 1
  fi
  fingerprint="$current"
done
mkdir -p qa-artifacts
python3 - "$mode" "$fingerprint" "$@" <<'PY'
import hashlib
import json
import sys
from pathlib import Path
mode, fingerprint, *paths = sys.argv[1:]
apks = []
for path in map(Path, paths):
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    apks.append({"name": path.name, "sha256": digest})
evidence = {
    "purpose": "QA only; not a production distribution candidate",
    "mode": mode,
    "certificate_sha256": fingerprint,
    "apks": apks,
    "signature_verified": True,
}
Path("qa-artifacts/qa-signing-provenance.json").write_text(
    json.dumps(evidence, indent=2) + "\n"
)
print(f"QA signing verified for {len(apks)} APK(s) using {mode} certificate.")
PY
