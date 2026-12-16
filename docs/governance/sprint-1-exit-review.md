# Sprint 1 exit review — 2026-12-15
Status: REOPENED — mandatory completion before Sprint 2. Prior timebox closure superseded by owner instruction.
## Verified evidence
- 315b8c572b647d7968a79cbcaccc79d02f2dc2b2: all eight workflows green; 253 tests passed, real disposable PostgreSQL state transitions and legacy RLS verified (49466626134).
- 9f1bf599a732fb7dbf8026949d3656de4bd43407: auth acceptance 49478253053, 253 passing tests; actual DB logs confirm transactional onboarding/linking denial, unchanged restricted attempts/session records, and both concurrent suspension/write lock orderings. Firebase emulator acceptance 49478252982 passed. Backend, quality, dependency, governance and deployed smoke passed.
- 957c9aea551ec5934b6398e454c86b9e44a35444: seven workflows including Mobile E2E 49478594111 passed, auth DB failed due to generated SQL delimiter. 1e0756f corrected opening only; auth 49480298496 still failed. Closure commit corrects closing delimiter; six dollar quote markers statically confirmed. Full rerun REQUIRED. No latest green claim.
- Actual emulator SDK/ASGI/PostgreSQL acceptance verified earlier, REST adapter mocked; Android launch/invalid phone QA verified, authenticated navigation not run. Public deployed smoke validates main only, not candidate.
## Mandatory Sprint 1 remaining work (no carryover)
S1-01 VERIFIED on d3d109e9ccca24553acab3e78ec2ed2cedfc0950: all eight workflows passed. Auth acceptance 49480482983: 253 tests, migration replay, restricted RPC replay/revision denial and concurrent write/suspension verified. Mobile 49480482969: build and two UI smoke flows passed. Reverify on final candidate; authenticated mobile tests remain outstanding.
S1-02 P0: account recovery and deletion request/execution, recent reauth, durable audit/retry, retention/legal approval and restore ledger. No destructive endpoint shipped.
S1-03 P0: direct REST read races, lifecycle flag compatibility, complete authorization endpoint and transaction audit; keep ACCOUNT_ACCESS_ENFORCED disabled pending approval.
S1-04 P0: isolated real hosted PostgREST/Firebase/Android authenticated QA, signed token/revocation, two-account semantics. Free project quota blocked staging; do not reuse production credentials/data.
S1-05 P0: independent security review, required branch checks, migration/backup restore, performance and rollback readiness.
## Decision
Prior timebox closure revoked. Sprint 2 blocked until every Sprint 1 acceptance item is implemented, verified on the final candidate, independently security-reviewed and owner approved. No exceptions or carryovers. No merge, production migration, spending or release approval. PR 67 remains draft.

## Engineering closure update — 2026-12-16

The following implementation work is now complete on the Sprint 1 candidate:

- Firestore lifecycle receipts are idempotent and transactionally lock the
  account into `deletion_pending` or `recovery_review` before returning a
  receipt.
- Firestore revocation processing uses an expiring transaction-backed lease;
  provider failures return the request to `pending` without claiming erasure.
- Immutable restore storage rejects symlinks and conflicting snapshots, and the
  disposable restore rehearsal records backup, restore, and total timings.
- Firestore identity access is fail-closed for every state other than explicit
  `active`; regression coverage passes.

The following are intentionally not self-certified: production provider
erasure/retention policy, cloud RPO/RTO evidence, independent security review,
real-device Google/SMS acceptance, two-user hosted acceptance, and owner
release approval. These require authorized human/provider access and remain
the only Sprint 1 exit gates.

## Current-branch re-audit update — 2026-12-16

The current branch is ahead of the historical candidate described above. The
following additional implementation blockers were fixed and verified locally:

- `18c7c4a`: Firestore practice-session reads and answer idempotency are bound
  to the requested `session_id`, preventing cross-session answer leakage.
- `ff4b171`: restore admission is fail-closed for missing, tampered,
  mismatched, or incomplete lifecycle ledgers; restore-gate tests pass.
- `a7e2af2`: Firebase mobile session lifecycle now protects account switches,
  stale onboarding/token refresh completions, OTP/Google async races, and
  provider error messaging. Mobile typecheck and source smoke tests pass.

These commits close engineering defects found during the current-branch audit;
they do not replace the external authentication, hosted two-user, provider
erasure, independent security-review, RPO/RTO, or owner-approval gates above.
