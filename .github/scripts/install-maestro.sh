#!/usr/bin/env bash
set -Eeuo pipefail
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
curl --fail --silent --show-error --location --retry 3 --proto '=https' -o "$tmp/maestro.zip" 'https://github.com/mobile-dev-inc/Maestro/releases/download/cli-2.14.0/maestro.zip'
printf '%s  %s\n' '8ec4d45b57d8fe1cabac5063fba93fe8badd1b0768a01918be2c192b28b96500' "$tmp/maestro.zip" | sha256sum --check --strict
unzip -q "$tmp/maestro.zip" -d "$tmp/unpacked"
test -x "$tmp/unpacked/maestro/bin/maestro"
dest="$HOME/.maestro/ci-2.14.0"
mkdir -p "$HOME/.maestro"
rm -rf -- "$dest"
mv "$tmp/unpacked/maestro" "$dest"
"$dest/bin/maestro" --version
printf '%s\n' "$dest/bin" >> "${GITHUB_PATH:?GITHUB_PATH required}"
