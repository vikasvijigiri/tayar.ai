# ADR 0002 — stable application identity
Proposed. Alternatives: provider UID primary key (migration coupling), email/phone merge (unsafe), stable UUID with verified mapping (candidate). Require both identities for linking, no silent merge, atomic provisioning, explicit recovery and history preservation. Review revocation, outages and deletion in LLD.
