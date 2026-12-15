# Sprint 1 — Authentication hardening
Owner instruction to continue after Sprint 0 engineering timebox acceptance. Baseline c3b7e82a2eeeb98f3a4f29d8d371e7a343bd30d9: all six PR workflows passed (Quality 49455660254, Backend 49455660274, Auth 49455660324, deployed smoke 49455660323, governance 49455660287, dependency 49455660285). C09 verified for that baseline only.
## Goal and acceptance
Complete critical auth coverage, schema reconciliation rehearsal, privacy/recovery review, staging isolation and actual response/device evidence. Preserve stable IDs, exact error semantics and data isolation. No production merge, migration, spending or deployment.
## Ordered backlog
1. C07: SDK initialization and failure tests, measure coverage, inspect provider error classification; no credential or network use in unit fixtures.
2. C06: reconcile live schema in disposable PostgreSQL, pre-migration history and idempotency; actual grant denial and rollback.
3. C04: review recovery/deletion and authorization lifecycle before implementation.
4. C08: isolated staging feasibility and allowlist, actual A/B API+DB and Android E2E.
5. C01/C10: required checks and independent security review before merge/release.
Each increment: tests first, review design, run RED where relevant, implement, verify CI and real staging as applicable. No artificial pass marks. Commercial/legal items remain release gates.
## First increment
Added nine SDK initialization/claims cases for existing app, invalid JSON, certificate/ADC, cache, failure sanitization. Execution and coverage pending. These mocks do not certify live provider availability.
