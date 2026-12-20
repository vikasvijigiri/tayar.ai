# Full-suite regression triage

Baseline 6eff7e0: 341 tests, 270 passed, 71 failed, 56% statement coverage. CI run 50051891133.

Firestore is the sole supported runtime backend: app.firestore_backend.is_enabled() always returns True. Many failing tests assert legacy Supabase behavior. Do not restore legacy authentication or disable access controls merely to make those tests pass. Migrate each security/behavior contract to mocked Firebase verification and Firestore repositories, including owner isolation, revocation, lifecycle restrictions, idempotency, malformed responses and unavailable provider behavior. Retain all tests and report failures until replacement equivalence is reviewed. Production remains blocked.
