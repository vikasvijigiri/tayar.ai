# Finding 01 — RED baseline, 2026-12-14
Commit 2b262e7ef6ae856d633b66e718273287b0e71ab3.
Run https://github.com/vikasvijigiri/tayar.ai/actions/runs/49350620222
API: 164 passed, 6 failed, 2.18s. Three failures are missing proposed onboarding endpoint; one ambiguous mapping accepted; two linking responses accepted invalid or mismatched learner IDs. The latter use simulated upstream responses, not production exploitation evidence.
Database: disposable PostgreSQL initialized and existing lifecycle script reached completion; new runner failed because proposed provision_firebase_identity function does not exist. No concurrency invariant has passed yet.
Live public baseline: GET /v1/config 200, 22528ms, expected exam and metrics, ai_enabled true, learner_services_enabled false. POST /v1/auth/link without credentials 401, 110ms, exact detail "Firebase bearer token and legacy Supabase session are both required." Config credentials redacted by runner. These are deployed main observations, not PR candidate validation. Cold start hypothesis unverified.
Remaining gates: complete positive onboarding API tests, property/boundary tests, resilience, actual provider credentials and isolated staging, two-user isolation, migration history preservation, mobile E2E and performance. Do not merge or implement fix until test design is complete. No production mutations.
