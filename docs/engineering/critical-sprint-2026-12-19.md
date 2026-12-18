# Critical sprint: backend boundaries, verification and billing

Baseline cb4dff0: 395 pytest passes, one skip; 73.19% coverage; nine engineering audit jobs passed; selected candidate Scorecard 9.3, repository 3.2. The Android native builds were still running. Results do not transfer to this commit.

## Backend
Extracted pure learning analytics and upstream contracts from main.py, retaining existing import names for callers and tests. Fixed malformed unhashable answer history fields. Added seeded invariant checks and contract error tests. No route signatures changed.

## Billing
Android digital subscriptions require Google Play Billing unless an applicable alternative billing program is configured. Implemented a standalone Google Publisher subscription verification boundary: scoped ADC, fixed host/package, bounded requests, no redirect, account HMAC, approved products, state/expiry and acknowledgment checks, token fingerprint, sanitized failures, and deterministic mocked tests. Production test purchases fail closed. This is intentionally NOT a checkout, entitlement store, purchase acknowledgment or live payment endpoint. No money can be collected. Do not enable the Pro purchase button until native Play Billing, test products and localized prices, durable transactional token/owner binding, entitlement checks, acknowledgment after fulfillment, RTDN and refund/revocation reconciliation, privacy/deletion retention, billing support and real license-tester acceptance are implemented. The purchase verifier is not a production authorization decision on its own.

Official implementation references: https://developer.android.com/google/play/billing/security and https://developers.google.com/android-publisher/api-ref/rest/v3/purchases.subscriptionsv2/get and https://support.google.com/googleplay/android-developer/answer/9858738.

## Native
The prior NDK preflight is in CI; verify the exact new APK and emulator run. Do not assume successful build proves signed release, ATF, Appium, Pixelmatch or MobSF acceptance. No bypasses, no production deployment.
