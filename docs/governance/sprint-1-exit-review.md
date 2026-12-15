# Sprint 1 exit review — 2026-12-15
Status: owner-directed timebox CLOSED WITH EXCEPTIONS. Not a passed release gate or complete feature acceptance. Owner instruction: "Close sprint 1".
## Verified evidence
- 315b8c572b647d7968a79cbcaccc79d02f2dc2b2: all eight workflows green; 253 tests passed, real disposable PostgreSQL state transitions and legacy RLS verified (49466626134).
- 9f1bf599a732fb7dbf8026949d3656de4bd43407: auth acceptance 49478253053, 253 passing tests; actual DB logs confirm transactional onboarding/linking denial, unchanged restricted attempts/session records, and both concurrent suspension/write lock orderings. Firebase emulator acceptance 49478252982 passed. Backend, quality, dependency, governance and deployed smoke passed.
- 957c9aea551ec5934b6398e454c86b9e44a35444: seven workflows including Mobile E2E 49478594111 passed, auth DB failed due to generated SQL delimiter. 1e0756f corrected opening only; auth 49480298496 still failed. Closure commit corrects closing delimiter; six dollar quote markers statically confirmed. Full rerun REQUIRED. No latest green claim.
- Actual emulator SDK/ASGI/PostgreSQL acceptance verified earlier, REST adapter mocked; Android launch/invalid phone QA verified, authenticated navigation not run. Public deployed smoke validates main only, not candidate.
## Carryover (release blocking)
S1-01 P0: verify exact closure commit CI, migration replay and learner RPC negative/positive acceptance; fix failures before merge or dependent changes.
S1-02 P0: account recovery and deletion request/execution, recent reauth, durable audit/retry, retention/legal approval and restore ledger. No destructive endpoint shipped.
S1-03 P0: direct REST read races, lifecycle flag compatibility, complete authorization endpoint and transaction audit; keep ACCOUNT_ACCESS_ENFORCED disabled pending approval.
S1-04 P0: isolated real hosted PostgREST/Firebase/Android authenticated QA, signed token/revocation, two-account semantics. Free project quota blocked staging; do not reuse production credentials/data.
S1-05 P0: independent security review, required branch checks, migration/backup restore, performance and rollback readiness.
## Decision
Timebox closed on owner instruction, incomplete work explicitly carried. Sprint 2 independent infrastructure work may proceed; no merge, hosted migration, spending or release approval. G6/G7/G8 and other unmet gates remain open. PR 67 stays draft.
