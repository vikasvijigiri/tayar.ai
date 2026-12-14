# Software requirements specification (draft)
## Functional acceptance
| ID | Acceptance |
|---|---|
| FR-01 | Verified provider maps to stable learner ID; concurrent retries idempotent; invalid/revoked denied; history unchanged |
| FR-02 | Only verified active questions; server grading; exact answer provenance; duplicate submission safe |
| FR-03 | Versioned assessment, deterministic scoring, missing answers handled; result explains limitations |
| FR-04 | Skill evidence records source, date, score and confidence; learner can inspect |
| FR-05 | Recommendations explain fit and gaps; no guaranteed outcome; versioned rules |
| FR-06 | Server-side membership and role checks; cross-tenant access denied |
| FR-07 | Entitlements server-derived; payment retries safe; refunds/reconciliation auditable; no live payment until approval |
| FR-08 | Consent, export, deletion and retention; sensitive data never logged |
| FR-09 | Loading/error/offline states, accessible labels, text scaling and supported Android versions |
## Proposed NFRs (benchmark and approve)
NFR-01 warm non-AI p95 ≤500ms, p99 ≤1s under defined workload; cold start measured separately.
NFR-02 availability 99.9% monthly, server errors <0.1%; free-tier feasibility unresolved.
NFR-03 no observed unauthorized access or integrity violation; least privilege, secret scanning, threat model.
NFR-04 RTO ≤60min, RPO ≤24h; restore drill required.
NFR-05 crash-free users ≥99.9%; physical Android, TalkBack, upgrade and offline tests.
NFR-06 critical acceptance 100%, backend coverage ≥85%, auth ≥95% proposed; risk-based testing.
NFR-07 cost per active learner and provider quotas measured; no paid infra without approval.
NFR-08 API schemas, backward compatibility, structured logs, traces, maintainability and data minimization.
Interfaces: Android client, FastAPI, identity provider, PostgreSQL, AI providers. Detailed contracts, ERD and threat model belong to Sprint 0C/0D. Requirements approval and traceability review pending.
