# High-level design — Sprint 0C candidate
Status: draft, architecture review pending. Existing baseline: React Native/Expo Android, FastAPI, Firebase identity with legacy Supabase Auth migration, Supabase PostgreSQL, Render, AI provider adapters. Live configuration not certified.
## Context and containers
Learner Android client → HTTPS API → identity verification, application domains and database. Faculty/admin/operator web clients are proposed, not deployed. External identity and AI providers are trust boundaries. No direct client access to privileged records or answer keys.
## Domain boundaries
Identity owns stable learner IDs and provider mapping; assessments owns versioned instruments and scores; exams owns verified content and attempts; skills owns evidence; careers owns recommendations; institutions owns membership and cohort authorization; commerce owns entitlements; analytics consumes authorized projections. AI is an adapter, never authoritative for grading or eligibility. Cross-domain calls use explicit interfaces; no circular dependencies. Modular monolith initially; extract services only with measured need.
## Deployment
Separate development, staging and production credentials/data. Existing single-instance Render baseline; no paid infrastructure approved. Stateless API target; process-local coordination not safe across replicas, distributed coordination gated by ADR and tests. PostgreSQL authoritative transactions; no cache as source of truth. CI builds immutable candidates; staging validates exact revision before production.
## Security and reliability
Verify provider token, resolve stable identity, check account status and resource authorization on every protected request. Service-role bypass risk requires explicit ownership filters and least privilege design. Tenant context derived from verified membership, never trusted client claims. Deny by default. Bounded concurrency, deadlines, idempotency, sanitized errors, audit events and redacted telemetry. Backup/restore and rollback rehearsals required.
## Open decisions
Role matrix, tenant lifecycle, assessment rubric, content licensing, payment scope, retention, workload and cost targets, provider outage behavior. Detailed ERD, sequences, threat model and API contracts follow review. No implementation authorization.
