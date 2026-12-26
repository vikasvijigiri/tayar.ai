# Staging design candidate
Use disposable local PostgreSQL plus provider emulators for deterministic CI; separate cloud project and service for real provider and Android E2E before release. Never reuse production credentials, user records, signing secrets or database endpoints in staging. Dedicated test identities A/B, synthetic licensed fixtures, isolated logs, feature flags and explicit environment identity. CI deploy exact immutable candidate; verify revision, schema, readiness, semantic response contracts, record isolation and rollback. Disable live commerce and restrict abuse/load to staging. Production main auto deploy makes merging a release action. Cost and free quota feasibility must be checked before provisioning; no paid infrastructure approved.

## Mutation guard contract
Authenticated test runner requires exact operator-approved HTTPS origin (AUTH_TEST_STAGING_URL), explicit confirmation, two distinct dedicated tokens and exact immutable 40-character revision. Before any write it reads /health/identity and requires exact {"environment":"staging","revision":"<sha>"}. The endpoint is implemented and fails closed outside the explicitly configured staging environment or if the immutable revision is missing. Real staging identity still must be independently verified during provisioning. Deployment config must independently prove separate database and Firebase project; marker alone is not isolation proof. No test tokens stored in Git. Unit tests cover denied origins, missing identity and revision mismatch. Authenticated cloud staging is not accepted until the isolated QA datastore, provider credentials and device flows have been verified.

## Staging runtime and load isolation

- The isolated Render service is manually deployed from `develop`, never from `main`. Its liveness check does not imply Firestore readiness. Do not give it production Firebase, AI or billing credentials.
- In `APP_ENVIRONMENT=staging`, the Admin SDK requires `FIREBASE_PROJECT_ID` and `FIREBASE_STAGING_PROJECT_ID` to agree, requires a different nonempty `FIREBASE_PRODUCTION_PROJECT_ID`, checks the explicit service-account JSON project and type, rejects alternate credentials/emulator routing, and refuses an existing SDK app for a different project. Set the approved project IDs independently during provisioning. Until QA credentials are installed and the isolated question bank is seeded, `/health/ready` must not be treated as passing.
- The read-only load runner requires exactly matching configured `STAGING_API_BASE_URL` and `QA_API_BASE_URL`, a valid expected revision, and a matching staging identity before each phase and after the workload. The manual workflow can run on a permanent branch only after verifying the isolated QA origin and exact deployed revision. It does not claim authenticated performance.
- Keep the free QA instance suspended when not under test; shared free compute/build/bandwidth quotas can affect existing services. Do not upgrade, configure live commerce, or provision paid services without separate authorization.

## Manual Firebase onboarding acceptance (isolated QA only)

After independently verifying the separate QA project/service-account credentials and seeding the QA question bank, configure the following values through the operator's secure environment (never commit tokens):

- `AUTH_TEST_STAGING_URL`: exact approved HTTPS QA API origin.
- `AUTH_TEST_EXPECTED_SHA`: exact 40-character deployed candidate commit.
- `AUTH_TEST_STAGING_CONFIRMED=yes`: explicit operator authorization for synthetic QA onboarding writes.
- `AUTH_TEST_FIREBASE_PROJECT_ID`: independently approved, distinct QA Firebase project.
- `AUTH_TEST_UID_A` / `AUTH_TEST_UID_B`: two distinct dedicated test account UIDs (not production or personal accounts).
- `AUTH_TEST_TOKEN_A` / `AUTH_TEST_TOKEN_B`: matching fresh Firebase ID tokens for the two test accounts.

From the repository root, run `python backend/scripts/auth_staging_e2e.py --base-url "$AUTH_TEST_STAGING_URL"` with the backend development dependencies installed. The script checks the token UID, project and expiry claims before any writes (the API performs actual signature, revocation and access verification), rechecks deployment identity and Firebase project before mutations, verifies stable native Firebase learner identity on retries and confirms rejection of an invalid token. Output is aggregate only.

This manual smoke does **not** prove cross-record authorization, Google/phone provider login, real device navigation, learner checkout or production release. Do not claim hosted acceptance until those separate checks pass. The QA service must remain suspended until the approved configuration is installed; no production credentials may be reused.
