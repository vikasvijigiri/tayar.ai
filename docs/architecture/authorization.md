# Authorization candidate
Default deny; authenticate then resolve stable app ID, check active account, membership, resource ownership and entitlement. Roles are server-derived, never client metadata.
| Capability | Learner | Faculty | College admin | Operator |
|---|---|---|---|---|
| Own personal history | own | own | own | own |
| Cohort learning reports | own | assigned cohort | own institution | audited support only |
| Assign practice | no | assigned cohort | own institution | authorized content operations |
| Manage memberships | no | no | own institution | audited provisioning |
| Publish questions | no | no | no | designated content role |
| Billing reconciliation | own receipt | no | institution scope | designated finance role |
| Raw identity credentials | no | no | no | no |
Multiple memberships allowed as candidate; context must be validated each request. Faculty cannot see unrelated personal practice. No parent/employer access in MVP. Privileged operator roles split, no blanket access. Membership removal immediately denies subsequent requests; no stale token-only role grants. Cross-tenant foreign keys, scoped repository queries and RLS defense in depth; service role bypasses RLS so API checks mandatory. Negative tests: forged tenant, IDOR, revoked membership, role escalation, cross-tenant joins, cache leakage, export and audit. Exact consent and role grant workflow pending owner review.
