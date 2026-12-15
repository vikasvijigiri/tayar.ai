# Requirements acceptance audit
Status: proposed corrections, owner review pending. Baseline 46e7664e10c18303965dcf5b1ffd66a875caf9e5.
## Gaps and decisions
- MVP scope ambiguous: distinguish engineering MVP (identity, verified practice, assessment, skill profile, recommendations, operator-managed pilot) from commercial release (licensed content, validated demand, paid entitlements, privacy and support). Faculty/admin self-service and employer matching deferred unless approved.
- Career eligibility is advisory skill fit, not official exam eligibility or employment guarantee. Official eligibility requires dated authoritative criteria; unknown information yields unknown, not rejection.
- Assessment scores require versioned rubric, missing-answer policy, evidence provenance, uncertainty and reproducibility. No unsupported psychometric claims.
- Identity: explicit new vs legacy linking, recovery without automatic merge, stable learner ID, account deletion and revocation. Design pending 0D.
- Tenancy: membership may be multiple; default deny, no cross-institution access; operator privileges audited. Exact roles pending 0C.
- Commercial: no live payments until approved; manual pilot reconciliation must be auditable, no card data stored.
- Content: verified answer correctness does not establish redistribution rights. Block public release until permission/licence documented.
- Privacy: age/consent, retention and deletion rules require legal review; no unnecessary sensitive inputs.
- NFRs: targets are proposals, define workload, measurement window, device/network matrix, denominator and exclusions before approval.
## Proposed acceptance cases
| ID | Requirement | Given / when / then |
|---|---|---|
| AC-01 | FR-01 | Valid new identity, repeated concurrent onboarding returns same UUID; revoked/invalid denied; legacy history unchanged |
| AC-02 | FR-02 | Active licensed question, submit answer, server grades against stored key; identical retry yields same result; conflicting retry rejected |
| AC-03 | FR-03 | Same assessment version and answers, repeated scoring yields same result; incomplete input follows documented policy |
| AC-04 | FR-04 | Completed assessment, profile shows evidence source/date/version and score; no evidence is labeled unknown |
| AC-05 | FR-05 | Profile with gaps, recommendation explains evidence and missing skills; no guarantee or unsupported eligibility claim |
| AC-06 | FR-06 | Two institutions and multi-membership learner, unauthorized reads/writes denied; membership removal revokes access |
| AC-07 | FR-07 | Repeated enrollment/payment event, entitlement changes once; refund/expiry removes access per approved rules |
| AC-08 | FR-08 | Data export/delete request, identity verified, only own data returned; deletion/retention outcome audited |
| AC-09 | FR-09 | Offline/slow network and large text/TalkBack, clear state and no duplicate submission; supported devices verified |
## Release gate
No acceptance case has passed merely by being documented. Owner approves scope and measurable targets; architecture and test design follow. Field validation remains a commercial gate; any earlier reversible engineering work requires explicit exception.
