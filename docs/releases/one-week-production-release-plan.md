# Tayar.ai — One-week Agile production-release plan

**Planning horizon:** seven calendar days  
**Goal:** produce a production-ready Android/API release within one week, subject to the explicit release gates below.  
**Release principle:** engineering can proceed in parallel, but production promotion, destructive data operations, and final approval remain serialized.

## Current baseline

The current branch already contains:

- Firebase authentication foundations and mobile session hardening.
- Firestore question-bank access and bounded content caching.
- Deterministic AI cache keys and answer-key leakage protection.
- Practice-session isolation fixes.
- Fail-closed restore admission checks.
- Fast CI/CD lanes and mobile safe-area/UI improvements.

The release branch must be cut from the exact SHA that passes all required checks. Local success is not a substitute for hosted acceptance.

## Parallel workstreams

| Workstream | Owner | Scope | Must not change |
|---|---|---|---|
| Backend/API | Agent A | API contracts, Firestore access, caching, authorization, health checks | Mobile UI and release workflows |
| Authentication/security | Agent B | Google/phone auth, token refresh, two-user isolation, security findings | Question content and unrelated UI |
| Mobile/release candidate | Agent C | Android build, safe-area/UI, lifecycle, Appetize, Maestro smoke | Backend schema and provider credentials |
| Operations/release | Agent D | Render health, CI/CD, rollback, backup evidence, release checklist | Feature behavior without an approved contract |
| Integration owner | Root/maintainer | Contracts, merges, conflict resolution, go/no-go decision | Unreviewed production mutations |

Each workstream uses a separate branch and pull request. Shared API or schema changes require a short written contract before implementation. Heavy Android/E2E jobs run on release candidates, main, nightly, or explicit labels—not on every UI iteration.

## Day-by-day sprint plan

### Day 1 — Release baseline and scope freeze

- Create the release branch from the latest approved mainline commit.
- Record commit SHA, API URL, Firebase project, APK fingerprint, and feature flags.
- Run fast CI, backend contract tests, mobile typecheck/source smoke, and dependency audit.
- Freeze new product features; only release blockers may enter afterward.
- Confirm the exact production configuration and rollback commit.

**Exit criteria:** clean working tree, reproducible build, no unresolved critical/high defect, release checklist opened.

### Day 2 — Backend reliability and content delivery

- Verify `/`, `/health`, `/health/ready`, `/v1/config`, and `/v1/questions` responses.
- Verify question counts, source metadata, pagination, validation, and absence of answer keys.
- Verify cache hit/miss behavior, TTL expiry, mutation isolation, and cache invalidation procedure.
- Run authorization tests for two learners and stale/revoked tokens.
- Confirm Firestore indexes, rules, quotas, and error handling.

**Exit criteria:** API contract tests pass; no cross-user or answer-key exposure; readiness and rollback checks documented.

### Day 3 — Authentication and authorization acceptance

- Test real Google sign-in on the signed candidate APK.
- Test real Indian phone OTP with `+91` prefilled.
- Test cancellation, invalid/expired OTP, resend cooldown, refresh, sign-out, relaunch, and account switching.
- Test two distinct users against history, practice, hints, exports, and lifecycle endpoints.
- Record redacted evidence only; never commit tokens, OTPs, or service-account keys.

**Exit criteria:** Google and phone authentication work end to end; two-user isolation passes; no known auth blocker.

### Day 4 — Mobile product and release-candidate QA

- Build the signed APK once from the release SHA.
- Upload the artifact to Appetize for rapid manual testing.
- Run focused Maestro smoke flows: launch, login screen, home, exam selection, question navigation, answer submission, history, sign-out.
- Verify safe-area behavior on compact and gesture-navigation devices.
- Check accessibility labels, touch targets, loading/error/empty states, and crash-free navigation.

**Exit criteria:** APK checksum recorded; smoke suite passes; no blocker-level UI or lifecycle defect.

### Day 5 — Operations, backup, and rollback rehearsal

- Verify Render deploy uses the release SHA and runtime-only build.
- Run post-deploy health and API smoke checks.
- Execute disposable backup/restore rehearsal with signed ledger validation.
- Record measured restore time, backup point, and known limitations.
- Test rollback to the previous known-good SHA in a non-production or controlled environment.
- Confirm alerts/logs for 5xx, latency, auth failures, Firestore failures, and AI provider failures.

**Exit criteria:** restore and rollback evidence attached; health gate passes; incident owner and rollback command documented.

### Day 6 — Final regression and independent review

- Run the complete required CI suite on the exact release SHA.
- Run Android APK and hosted mobile E2E once.
- Run dependency/security scanning and review high/critical findings.
- Complete an independent security review of authentication, authorization, answer protection, lifecycle, and secrets.
- Review privacy/retention and provider-erasure decisions.

**Exit criteria:** all required checks green; no unresolved critical/high security issue; independent reviewer approval recorded.

### Day 7 — Go/no-go and production promotion

- Confirm owner approval and release notes.
- Confirm production flags are intentional and defaults are safe.
- Promote backend and release the APK only if every mandatory gate is green.
- Run immediate production smoke checks.
- Monitor errors, latency, authentication success, Firestore failures, and crash reports.
- Keep rollback ready for the first observation window.

**Exit criteria:** production smoke passes, monitoring is active, release evidence is stored, and rollback remains available.

## Mandatory production gates

Production release is **blocked** if any of these are missing:

- Real Google and phone authentication acceptance.
- Two-user authorization/isolation evidence.
- Required CI, APK, and mobile E2E checks.
- No answer-key leakage or cross-account data access.
- Backup/restore and rollback evidence.
- Independent security review for security-sensitive changes.
- Approved retention/provider-erasure policy where applicable.
- Owner go/no-go approval.

If an external gate is unavailable, mark the release **release candidate only**; do not bypass it with a production credential, test token, or manual database mutation.

## Definition of Done

An item is done only when:

1. Acceptance criteria and tests exist.
2. The implementation is merged into the release branch.
3. Fast CI passes and required heavy checks pass when applicable.
4. The behavior is verified against the intended environment.
5. Evidence is recorded with SHA, timestamp, environment, and redacted results.
6. Rollback and ownership are known.

## Release cadence

- Small PRs, one concern per PR.
- Fast feedback on every PR.
- Full Android/E2E on release candidates, main, nightly, or explicit labels.
- Daily 15-minute blocker review.
- No unrelated feature work after Day 1 scope freeze.
- Production changes only after the go/no-go checklist is complete.

## Post-release follow-up

After the first production observation window, create the next sprint backlog for:

- Measured performance and capacity improvements.
- Shared cache/Redis only if multi-instance traffic justifies it.
- Expanded verified question ingestion and review tooling.
- Crash analytics and SLO dashboards.
- Recovery reviewer workflow and complete provider-erasure automation.
- Additional exams and learner services.
