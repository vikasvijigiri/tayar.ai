# Backend, authentication and service audit

> **Status clarification (2026-12-14):** Historical audit at its stated baseline; mobile authentication has since changed. See [current authentication checklist](../releases/mobile-authentication.md).


Date: 11 December 2026 (Asia/Kolkata). Baseline: `d6b309a`.
Work is edited in the desktop workspace; all runtime checks and tests run in cloud CI.
This audit does not approve production release or change production configuration.

## Assessment

The project has a useful early-access backend, but is not yet demonstrated to be
production-ready. Positive foundations include server-side grading, verified-content
allowlisting, authenticated ownership filters, database-backed answer idempotency,
bounded outbound pools, AI concurrency limits, retries for safe reads, and private
cache controls. The 50-question bank is not a full exam preparation service.

The mobile login screen exists (phone OTP and Google OAuth with PKCE). Tokens are
stored in Expo SecureStore. Mobile still uses Supabase Auth. Firebase verification
and dual-token account linking exist on the backend; mobile Firebase sign-in and
new Firebase-only learner onboarding are not implemented. Do not announce a
completed Firebase migration.

Authorization is an API/data-access responsibility, not a standalone page. Current
learner endpoints derive the learner from a verified bearer token. There are no
implemented admin, teacher, classroom, subscription or paid-content permission
models. A future admin screen must have independent server-side role enforcement.

## Endpoint inventory

Base: `https://tayar-ai-api.onrender.com`. The existing versioned resource paths are
reasonable; cosmetic URL renaming would break clients without improving security.

| Method/path | Intended access and behavior | Audit result |
|---|---|---|
| GET `/health` | Public process liveness | Cloud monitor verifies 200 and payload |
| GET `/health/ready` | Public dependency readiness | Verifies DB and published bank; does not prove login or grading |
| GET `/metrics` | Dedicated scraper bearer token, or 404 when disabled | Fixed monitors to reject anonymous 200 and accept 401/404 |
| GET `/v1/config` | Public exam/provider configuration and publishable auth key | Only successful responses should be publicly cached; fixed |
| GET `/v1/questions` | Public verified bank; optional verified bearer enables personalization | Answer/solution fields excluded; pagination bounded per page |
| POST `/v1/questions/{question_id}/answer` | Verified learner plus UUID idempotency key | Fixed UUID JSON serialization; grading and ownership stay server-side |
| GET `/v1/attempts/history` | Verified learner, explicit owner filter | Two-user live isolation evidence still required |
| GET `/v1/attempts/summary` | Verified learner, explicit owner filter | Reads at most 1,000 rows; totals are a recent window, not lifetime totals |
| POST `/v1/ai/hint` | Verified learner, verified source solution, process-local quota | Distributed quota/cost control required before scaling |
| POST `/v1/auth/refresh` | Refresh-token credential, no access token required | Rotation is implemented; real concurrent/revoked-session tests outstanding |
| POST `/v1/auth/link` | Both Firebase and legacy Supabase credentials | No mobile integration; rollout/configuration and collision tests required |
| POST `/v1/attempts/preview` | Disabled in production | Anonymous monitor checks 404 |
| GET `/docs`, `/redoc`, `/openapi.json` | Framework API documentation | No typed response models or OpenAPI bearer-security declarations on learner routes |

SMS OTP, OTP verification, Google authorization/code exchange and logout call
Supabase `/auth/v1/*` directly from mobile. They are not missing FastAPI login routes.
Their provider configuration and actual user journeys must be tested separately.

## Fixes in this branch

1. Serialize the validated question UUID as a string before HTTPX encodes the
   attempt write. New test uses real HTTPX serialization with a mock transport;
   earlier dictionary-only fakes could not detect this failure.
2. Use bounded route templates for overload metrics instead of arbitrary URL paths.
3. Cache only successful public configuration, never method errors.
4. Add `WWW-Authenticate: Bearer` to 401 responses and expose request IDs, retry
   hints and authentication challenges to allowed browser clients.
5. Align both public monitors with private/disabled metrics. A configured scraper
   token must successfully scrape; an anonymous request must be rejected.

## Remaining release blockers and priorities

### P1: Authentication and identity continuity

- The identity foundation migration backfills existing users and changes the attempt
  foreign key to `app_users`, but no trigger or provisioning path creates those rows
  for later Supabase sign-ups. If applied as written, new users can authenticate but
  fail to save attempts. Prepare an additive provisioning migration, exercise fresh
  sign-up and linking after migration, and rehearse rollback on staging before rollout.
- Backend CI validates the base schema/seed/RLS but does not apply and validate the
  Firebase foundation/linking migrations. Add migration and concurrent-link coverage.
- Google callback parsing extracts a code without explicitly checking callback
  scheme/host/path against the expected redirect. Add exact callback validation and
  cancellation/mismatch tests while preserving PKCE.
- Session epoch checks exist, but SecureStore writes in `storeSession` are asynchronous
  and not serialized with sign-out. Review concurrent refresh/sign-out/account-switch
  behavior with controlled storage promises; prevent stale sessions from being restored
  or cleanup from deleting a newer account's session.
- Prove real OTP delivery/verification, Google OAuth, expired/revoked tokens, refresh
  rotation and sign-out on a hosted Android test device using a non-production tenant.
  Public health checks and mocked token tests cannot establish these outcomes.

### P1: Authorization and API abuse

- Attempt reads/writes now use the service-role key, which bypasses RLS. API ownership
  filters are therefore critical. Test two authenticated users through every private
  endpoint as well as direct database RLS; do not describe API writes as user-token RLS.
- Add explicit bounded rate controls for refresh/link/answer and public expensive reads,
  with shared storage before multiple workers/instances. Admission limits bound
  concurrency, not per-user abuse. Hint throttling is currently process-local.
- Separate staging configuration from production; keep Firebase cutover off until the
  identity lifecycle and rollback are verified. Do not use production for load testing.

### P2: API contracts and operability

- Add typed response models, documented auth requirements and error responses to
  OpenAPI. Standardize error bodies and ensure unexpected errors retain request IDs
  without exposing secrets. Avoid a breaking envelope migration without versioning.
- Make summary-window semantics explicit or compute lifetime aggregates in SQL.
  Add a deterministic tie-breaker for history pagination; consider cursor pagination
  and bounded offsets for a larger bank/history.
- Readiness should eventually verify the enabled identity schema, not only the bank.
  Keep expensive readiness checks from becoming an unbounded dependency probe.
- Pin tested dependency versions/lockfiles, extend migration CI, configure private
  metrics scraping and alert delivery, and rehearse backups and rollback.
- Update older README statements: public metrics and user-token attempt writes are
  no longer accurate. Keep all run/build/test instructions cloud-oriented for this workflow.

## Product/service additions, in order

1. Finish reliable onboarding, account recovery, account deletion/export and a clear
   privacy/retention flow before adding payment or another auth provider.
2. Expand source-verified content across the actual RRB NTPC syllabus. SSC and classroom
   offerings are currently discovery content, not complete backend services.
3. Add durable practice/test sessions, resume, submission receipts and result review;
   the present client timer and attempt stream are not a server-managed mock exam.
4. Add bookmarks, mistake review and scheduled revision based on explicit learner data.
5. Add a verified-content review/correction queue with protected staff roles and audit logs.
6. Add classroom enrollment/support and subscription entitlements only when their
   offerings and access rules are defined; do not infer entitlement from mobile UI state.

Durable practice sessions, due-mistake revision and account export are now present
behind a feature flag. Enabling them requires applying the migration, running the
disposable PostgreSQL learner-service test, and completing staging verification.
Account deletion and retention approval remain outstanding.

## Evidence and limits

- Historical [deployed smoke](https://github.com/vikasvijigiri/tayar.ai/actions/runs/48633079381)
  passed public/readiness/negative-auth checks on the baseline.
- Historical [live monitor](https://github.com/vikasvijigiri/tayar.ai/actions/runs/48634457274)
  passed health/readiness/config/questions, then failed on intentionally disabled metrics.
- Earlier backend failures on `1ddaa945` concerned the prior legacy identity lookup;
  they are not evidence that the current baseline has the same failure.
- PR #57 carries the current cloud test evidence. A passing public monitor does not
  prove successful login, authenticated authorization, AI generation or attempt persistence.
- Production provider settings, tenant data, SMS delivery, signing and real device
  behavior were not modified or certified in this audit.

Reference: [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
for HTTPS, endpoint authorization, validation, status codes and sensitive-response controls.
