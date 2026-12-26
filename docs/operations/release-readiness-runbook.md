# Tayar.ai release-readiness runbook

> **Status clarification (2026-12-14):** Section 1 and the Supabase OTP owner checklist are legacy instructions; do not use them as Firebase E2E evidence. See [current authentication checklist](../releases/mobile-authentication.md). Other sections remain subject to release verification.


This runbook separates repository work from account-owner configuration. Never paste secret values into issues, pull requests, chat messages, logs or source files.

## 1. Authenticated Android E2E

Use a dedicated non-production Supabase project and test user. In GitHub repository Settings → Secrets and variables → Actions, configure:

- TEST_PHONE: dedicated test account phone in E.164 format.
- TEST_OTP: fixed OTP supported only by the non-production test project.

Then run Actions → Mobile E2E → Run workflow on main. Confirm the authenticated-navigation Maestro flow appears in the uploaded JUnit/evidence artifact and is not marked skipped. The test account must contain no real learner data. Do not use personal phone numbers, production OTP settings or production credentials.

## 2. Production Android signing

The existing automated APK is QA-signed. Production releases require a persistent, backed-up release keystore owned by the project. Configure these GitHub Actions secrets only after creating and securely backing up the keystore:

- ANDROID_KEYSTORE_BASE64
- ANDROID_KEYSTORE_PASSWORD
- ANDROID_KEY_ALIAS
- ANDROID_KEY_PASSWORD

Use a dedicated release workflow to decode the keystore only into the runner temporary workspace, set restrictive file permissions, sign the candidate, verify package identity and signature, and delete temporary key material in an unconditional cleanup step. Never commit a keystore or use an ephemeral key for production upgrades. Verify an upgrade install over the previous signed build before release.

## 3. Render metrics

The Render blueprint declares METRICS_BEARER_TOKEN as sync: false. In the Render service environment, generate a high-entropy random token (at least 32 bytes), save it in the service secret store and redeploy. Configure the metrics scraper with the same token using its secret facility. Verify:
- GET /metrics without authorization returns 401.
- An incorrect token returns 401.
- The correct bearer token returns Prometheus text.
- The token never appears in dashboards, URLs, logs or source control.

If no scraper is configured, leave the token unset; the endpoint remains disabled (404). Do not make metrics public.

## 4. Staging load evidence

Configure the GitHub Actions repository secret STAGING_API_BASE_URL to the HTTPS base URL of an isolated staging deployment. Its hostname must contain a clear staging, preview, test or qa label. Production hostnames are rejected by the test harness.

Run Actions → Staging load test on main, type I_CONFIRM_STAGING_ONLY, and select a profile:
- smoke: 2 workers, 10 seconds.
- ramp: 2 → 5 → 10 workers.
- spike: 20 workers for 15 seconds.
- soak: 10 workers for 2 minutes.
- release: bounded ramp + spike + soak sequence.

The test sends GET requests only to /health and /v1/config; it does not submit answers, generate billable AI hints, read metrics or mutate data. Default release thresholds are p95 <= 2 seconds and error rate <= 1%. Retain and review the JSON artifact; a green run is staging evidence, not production capacity certification.

## 5. Distributed Redis coordination

Do not scale the API beyond one instance until the Redis ADR has been implemented and its two-process integration and failure tests pass. Provisioning a managed Redis service is an account-owner/cost decision; the repository does not create paid infrastructure automatically.

## Account-owner completion checklist

- [ ] Dedicated non-production Supabase OTP test account and GitHub secrets configured.
- [ ] Authenticated Maestro navigation completed without skip.
- [ ] Persistent production Android keystore created, backed up and GitHub secrets configured.
- [ ] Signed upgrade candidate verified on a device/emulator.
- [ ] Render metrics bearer token configured only if a private scraper is ready.
- [ ] Staging deployment and STAGING_API_BASE_URL configured.
- [ ] Ramp/spike/soak staging reports reviewed and attached to release evidence.
- [ ] Managed Redis provider/cost approved, provisioned in staging and integration rollout completed.

## Firebase release clarification — 2026-12-16

Firebase is the active authentication provider. The historical Supabase OTP
paragraph above is retained only for audit history and must not be used as
release evidence. Use dedicated non-production Firebase test accounts/project.
Verify Google sign-in, Indian phone sign-in with `+91`, invalid/expired OTP,
resend cooldown, refresh, sign-out, relaunch, account switching, authenticated
navigation, practice, history, and restriction denial on the exact release SHA.
Never commit OTPs, bearer tokens, or Firebase service-account JSON.

### Staging branch ownership

The permanent QA source is `develop`, synchronized by fast-forward from the authoritative production branch `main`. Develop must never be ahead or divergent and may lag by at most two first-parent release commits. The staging-only load workflow permits either permanent branch only when the isolated QA origin and its exact deployed revision match. Keep the QA service suspended until its branch reference is migrated to `develop` and approved QA configuration is verified. Do not resume it or delete a branch still referenced by Render merely to complete repository cleanup.
