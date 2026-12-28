#!/usr/bin/env bash
# Run once, on the repository owner's trusted computer. Never run in CI.
set -euo pipefail
umask 077
repo=vikasvijigiri/tayar.ai
environment=android-production
endpoint="repos/$repo/environments/$environment"
alias_name=tayar-production
names='^(ANDROID_KEYSTORE_BASE64|ANDROID_KEYSTORE_PASSWORD|ANDROID_KEY_ALIAS|ANDROID_KEY_PASSWORD)$'
die() { printf '%s\n' "$*" >&2; exit 1; }

[[ $# == 1 && $1 == /* ]] || die 'Usage: bash provision-android-production-signing.sh /absolute/private/backup-directory'
backup=$1
[[ ! -e "$backup" && ! -L "$backup" ]] || die 'Backup path already exists. Refusing to replace any key.'
for cmd in gh jq openssl keytool base64 tr git awk grep; do command -v "$cmd" >/dev/null || die "Missing $cmd"; done
# Older distro GitHub CLI builds do not support formatting flags on list commands.
# REST reads still fail closed and never retrieve secret values.
gh secret set --help | grep -F -- '--env' >/dev/null || die 'GitHub CLI does not support environment secret writes. Upgrade it before continuing.'
parent=$(dirname -- "$backup")
[[ -d "$parent" ]] || die 'The parent directory must already exist.'
if git -C "$parent" rev-parse --is-inside-work-tree >/dev/null 2>&1; then die 'Backup must be outside all Git working trees.'; fi
gh auth status --hostname github.com >/dev/null 2>&1 || die 'Authenticate GitHub CLI on your trusted computer first (gh auth login).'
[[ $(gh api user --jq .login) == vikasvijigiri ]] || die 'The connected GitHub account is not the repository owner.'
gh api "repos/$repo" | jq -e '.default_branch == "main" and .permissions.admin == true' >/dev/null || die 'Expected main and repository admin access.'
workflow=$(gh api "repos/$repo/contents/.github/workflows/android-apk.yml?ref=main" --jq .content | tr -d '\r\n')
printf '%s' "$workflow" | base64 --decode | grep -F 'ANDROID_RELEASE_CERT_SHA256' >/dev/null || die 'Protected signing workflow is not on main yet. Stop.'
repo_secrets=$(gh api --paginate "repos/$repo/actions/secrets?per_page=100" --jq '.secrets[].name')
if printf '%s\n' "$repo_secrets" | grep -Eq "$names"; then die 'Existing repository signing secrets detected. Do not overwrite or rotate an existing key.'; fi

printf 'Use an encrypted local disk, outside any Git repository or synced folder. Back up the key/passwords securely and separately.\n'
read -r -p 'Type CREATE TAYAR KEY to confirm this is the first production key: ' confirmation
[[ $confirmation == 'CREATE TAYAR KEY' ]] || die 'Cancelled; no key created.'

envs=$(gh api --paginate "repos/$repo/environments" --jq '.environments[].name')
if ! printf '%s\n' "$envs" | grep -Fxq "$environment"; then
  gh api --method PUT "$endpoint" -F 'deployment_branch_policy[protected_branches]=false' -F 'deployment_branch_policy[custom_branch_policies]=true' >/dev/null
  gh api --method POST "$endpoint/deployment-branch-policies" -f name=main -f type=branch >/dev/null
fi
gh api "$endpoint" | jq -e '.deployment_branch_policy.custom_branch_policies == true and .deployment_branch_policy.protected_branches == false' >/dev/null || die 'Environment does not have the expected custom branch restriction.'
gh api "$endpoint/deployment-branch-policies?per_page=100" | jq -e '.total_count == 1 and .branch_policies[0].name == "main" and .branch_policies[0].type == "branch"' >/dev/null || die 'Environment must allow exactly main (branch), not tags or wildcards.'
env_secrets=$(gh api --paginate "$endpoint/secrets?per_page=100" --jq '.secrets[].name')
if printf '%s\n' "$env_secrets" | grep -Eq "$names"; then die 'Existing environment signing secrets detected. Do not overwrite or rotate.'; fi
env_vars=$(gh api --paginate "$endpoint/variables?per_page=100" --jq '.variables[].name')
if printf '%s\n' "$env_vars" | grep -Fxq ANDROID_RELEASE_CERT_SHA256; then die 'Existing certificate fingerprint detected. Do not overwrite.'; fi

mkdir -m 700 -- "$backup"
trap 'printf "Setup stopped. Keep the private directory; do not run again or generate another key. Review any partial environment setup.\n" >&2' ERR
openssl rand -hex 32 > "$backup/store-password"
openssl rand -hex 32 > "$backup/key-password"
keytool -genkeypair -noprompt -storetype JKS -keystore "$backup/tayar-production.jks" \
  -storepass:file "$backup/store-password" -keypass:file "$backup/key-password" \
  -alias "$alias_name" -keyalg RSA -keysize 3072 -validity 10950 \
  -dname 'CN=Tayar.ai Production, O=Tayar.ai, C=IN'
keytool -exportcert -keystore "$backup/tayar-production.jks" -storepass:file "$backup/store-password" \
  -alias "$alias_name" -file "$backup/tayar-production.cer"
fingerprint=$(openssl dgst -sha256 -r "$backup/tayar-production.cer" | awk '{print $1}')
[[ $fingerprint =~ ^[a-f0-9]{64}$ ]] || die 'Certificate fingerprint validation failed.'
printf '%s\n' "$fingerprint" > "$backup/certificate-sha256.txt"
sha1=$(openssl dgst -sha1 -r "$backup/tayar-production.cer" | awk '{print $1}')
[[ $sha1 =~ ^[a-f0-9]{40}$ ]] || die 'Certificate SHA-1 fingerprint validation failed.'
printf '%s\n' "$sha1" > "$backup/certificate-sha1.txt"
printf '%s\n' "$alias_name" > "$backup/alias.txt"

base64 < "$backup/tayar-production.jks" | tr -d '\r\n' | gh secret set ANDROID_KEYSTORE_BASE64 --repo "$repo" --env "$environment"
tr -d '\r\n' < "$backup/store-password" | gh secret set ANDROID_KEYSTORE_PASSWORD --repo "$repo" --env "$environment"
printf '%s' "$alias_name" | gh secret set ANDROID_KEY_ALIAS --repo "$repo" --env "$environment"
tr -d '\r\n' < "$backup/key-password" | gh secret set ANDROID_KEY_PASSWORD --repo "$repo" --env "$environment"
gh api --method POST "$endpoint/variables" -f name=ANDROID_RELEASE_CERT_SHA256 -f value="$fingerprint" >/dev/null
actual=$(gh api --paginate "$endpoint/secrets?per_page=100" --jq '.secrets[].name' | grep -Ec "$names")
[[ $actual == 4 ]] || die 'Not all four secrets are present.'
[[ $(gh api "$endpoint/variables/ANDROID_RELEASE_CERT_SHA256" --jq .value) == "$fingerprint" ]] || die 'Fingerprint variable did not match.'
printf 'Provisioned the production signing environment. Public certificate SHA256: %s\n' "$fingerprint"
printf 'Public certificate SHA1: %s\n' "$sha1"
printf 'Register both public fingerprints in Firebase for ai.tayar.adaptive, then refresh the production google-services.json secret before dispatch.\n'
printf 'Keep your private backup available for every future app update. No release was dispatched.\n'
