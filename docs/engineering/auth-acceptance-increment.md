# Sprint 0 / Finding 01 — identity acceptance
Status: proposed design; release blocked pending evidence.
## Business alignment
A learner must join a free career assessment or paid exam course without losing progress. Stable identity is prerequisite to future college membership and entitlements. No paid infrastructure or automatic account merging is authorized.
## Requirements
- AUTH-01: verified new Firebase learner can obtain a stable application identity.
- AUTH-02: repeated and concurrent provisioning returns the same UUID, without orphan rows.
- AUTH-03: legacy learners retain history; linking requires proof of both identities. Never merge by phone/email.
- AUTH-04: invalid, expired and revoked credentials cannot provision or read data.
- AUTH-05: provider/database failures fail closed with sanitized errors.
- AUTH-06: two learners cannot access each other's records.
- AUTH-07: actual Google and phone login, refresh and logout work on staging Android.
## Design decision
Use explicit authenticated onboarding rather than silently provisioning in the existing resolver: an unlinked identity may belong to a legacy learner. Offer explicit new-account or verified legacy-link choice. Proposed POST /v1/auth/onboard returns stable learner UUID; transactional service-only RPC enforces unique provider subject and atomic creation. Existing resolver remains fail-closed. No client-supplied learner ID. Review mobile flow and migration before implementing.
## Acceptance and traceability
AUTH-01/02: API contract, SQL transaction and parallel onboarding tests; compare returned UUID with identity and app_users rows.
AUTH-03: migration and linking regression, collisions, history preservation.
AUTH-04/05: unit and integration negative tests, exact safe error body, no writes, no secrets.
AUTH-06: two-user staging API and database assertions.
AUTH-07: actual provider/device E2E, session refresh and logout races.
Public smoke: real HTTPS health/config and anonymous protected route; validate JSON content and headers against source contract. Authenticated staging smoke must use dedicated identities. No production mutations or load tests.
## Gates
Write tests before implementation; run baseline RED and existing regression suite; implement; rerun; deploy isolated staging; capture redacted response bodies, expected values, database effects and commit identity. Do not merge until acceptance evidence exists. Missing credentials or staging are blockers, not passes.
