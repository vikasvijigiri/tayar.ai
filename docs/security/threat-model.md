# Sprint 0D STRIDE threat model — draft
Assets: credentials, stable IDs, learning history, answer keys, memberships, entitlements, audit records. Trust boundaries: device/API, API/identity provider, API/database, CI/release, AI adapter. Threat actors: anonymous caller, malicious learner, compromised staff/device/dependency.
| STRIDE | Scenario | Control | Required evidence |
|---|---|---|---|
| Spoofing | forged/revoked token, recycled phone | provider verification, explicit linking, recovery proof | invalid/revoked/device tests |
| Tampering | supplied learner ID, duplicate link | server-derived ID, unique constraints, atomic writes | concurrency and negative DB tests |
| Repudiation | disputed account link or admin action | redacted audit, correlation, immutable event policy | audit review |
| Disclosure | cross-user records, token/answer leakage | scoped queries, safe projections, no-store, redaction | A/B API+DB, log inspection |
| Denial | onboarding flood/provider outage | admission limits, quotas, deadlines, safe failure | staging load and fault tests |
| Elevation | service-role exposure, forged membership | least privilege, grant checks, default deny | role denial and secret scans |
Additional risks: automatic main deploy, schema drift, backup uncertainty, prompt injection, dependency compromise. Controls planned not implemented. OWASP API/MASVS control review and independent security acceptance remain open. No live attack testing authorized.
