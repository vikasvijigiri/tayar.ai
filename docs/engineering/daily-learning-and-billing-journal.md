# Daily learning and payment journal increment

Verified prior commit dc72f1c: 433 tests passed, one skipped, 74.02% line coverage, 9/9 Engineering Audit jobs passed, selected candidate Scorecard 9.3. New commit requires fresh results.

- Extracted daily-learning calendar and revision policy into a separate module. Today now derives streak, daily goal and due revision from the latest 200 verified exam attempts rather than hardcoded zero streak/revision. Revision availability reflects the existing learner-services feature flag. These counts are bounded recent-history observations, not lifetime or exhaustive statistics; a long streak or due set may be underestimated. Existing API schema remains compatible.
- Added direct Today route tests covering owner scope, missing authentication, failure sanitization, date boundaries, future timestamps, duplicates and active session navigation.
- Added a transactional Firestore receipt journal for trusted verified observations. One purchase fingerprint binds to one active learner and product; stale observations, conflicts, acknowledgment regression and terminal revocation are enforced. No raw token, client endpoint, payment acceptance, or entitlement access is enabled. Fake Firestore tests cover write ordering and owner binding, not real concurrent production acceptance.
- Pending before launch: encrypted token custody and key lifecycle, real emulator concurrency test, native Play Billing, verification endpoint rate limits and feature gate, acknowledgment after durable fulfillment, RTDN authenticated ingestion and scheduled reconciliation, entitlement authorization, account deletion and refund retention policy, real store price and test purchases. The journal alone is NOT sufficient to grant access.

Android previous builds were cancelled by later pushes; latest preflight passed but compilation was still in progress. Avoid calling the native gate passed until the full same-commit run finishes.
