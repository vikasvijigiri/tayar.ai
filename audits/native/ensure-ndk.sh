#!/usr/bin/env bash
# Hosted Linux runner preflight. Keep in sync with Expo/RN generated Gradle NDK.
set -Eeuo pipefail
version="27.1.12297006"
sdk="${ANDROID_HOME:?ANDROID_HOME is required}"
ndk="$sdk/ndk/$version"
manager="$sdk/cmdline-tools/latest/bin/sdkmanager"
test -x "$manager"
valid() {
  [[ -f "$ndk/source.properties" && -x "$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/clang" ]] &&
    grep -Eq "^Pkg.Revision[[:space:]]*=[[:space:]]*27[.]1[.]12297006[[:space:]]*$" "$ndk/source.properties"
}
if valid; then
  echo "Required Android NDK already verified: $version"
  exit 0
fi
for attempt in 1 2 3; do
  # sdkmanager owns the SDK directory. Only remove this exact invalid version.
  if [[ -e "$ndk" ]]; then rm -rf -- "$ndk"; fi
  if timeout 240 "$manager" --sdk_root="$sdk" --install "ndk;$version" && valid; then
    echo "Required Android NDK installed and verified: $version"
    exit 0
  fi
  echo "Android NDK installation failed (attempt $attempt of 3)." >&2
  if [[ "$attempt" != 3 ]]; then sleep "$((attempt * 5))"; fi
done
echo "Required Android NDK unavailable or corrupt; refusing Gradle build." >&2
exit 1
