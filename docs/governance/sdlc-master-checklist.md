# Tayar.ai — 360° Agile SDLC master checklist

Status: proposed governance baseline; no gate is certified complete. Owner approval and evidence required. Track each stage in order; iterate within sprints. Independent work may proceed without bypassing mandatory gates, except Sprint 2 is explicitly blocked until complete Sprint 1 acceptance. Existing tests and documentation must be reconciled, not discarded. No paid infrastructure without approval.

## A. Discovery and strategy
- [ ] **Phase acceptance**
- [ ] **01 — Ideation**
  - [ ] Problem statement, target users, jobs to be done, hypotheses and success criteria.
- [ ] **02 — Market research**
  - [ ] Customer interviews, competitor analysis, local demand, willingness to pay, market sizing and evidence quality.
- [ ] **03 — Feasibility**
  - [ ] Technical, financial, legal, operational feasibility; risks, dependencies, cost and free-tier limits.
- [ ] **04 — Business model**
  - [ ] Pricing, acquisition funnel, college partnerships, revenue sharing, unit economics, cash flow and validation.
- [ ] **05 — Product strategy**
  - [ ] Vision, personas, differentiation, measurable outcomes and product principles.
- [ ] **06 — Roadmap**
  - [ ] MVP boundaries, milestones, dependencies, prioritization and release scope.
- [ ] **G1 — Business feasibility approved**

## B. Requirements engineering
- [ ] **Phase acceptance**
- [ ] **07 — BRD**
  - [ ] Objectives, stakeholders, business rules, constraints, assumptions, exclusions and measurable business outcomes.
- [ ] **08 — PRD**
  - [ ] Personas, journeys, features, scope, success metrics, edge cases and prioritization.
- [ ] **09 — SRS**
  - [ ] Functional requirements with unique IDs.
  - [ ] NFRs: latency, throughput, availability, scalability, security, privacy, accessibility, compatibility, maintainability, recovery and cost.
- [ ] **10 — Acceptance definition**
  - [ ] Epics, stories, acceptance criteria, negative scenarios, requirements traceability matrix (RTM).
- [ ] **G2 — Requirements reviewed and approved**

## C. Architecture and design
- [ ] **Phase acceptance**
- [ ] **11 — HLD**
  - [ ] Audit existing architecture and reconcile documentation.
  - [ ] C4 context, container and component diagrams; deployment topology.
  - [ ] Domain boundaries, technology alternatives, integration and data flows.
  - [ ] Capacity model, scaling, reliability, failure modes, cost model and ADRs.
- [ ] **12 — LLD**
  - [ ] Component interfaces, class diagrams, ERD, constraints, indexes, migrations.
  - [ ] OpenAPI requests, responses, error schemas, versioning and compatibility.
  - [ ] Sequence, activity and state diagrams; algorithms and business rules.
  - [ ] Transaction isolation, concurrency, idempotency, caching, retries, timeouts, fallbacks.
  - [ ] Identity lifecycle, multi-tenant ownership, roles, entitlements, account linking and recovery.
- [ ] **13 — UX/UI**
  - [ ] Journeys, navigation, wireframes, prototypes, design system.
  - [ ] Loading, empty, error, success, offline states; accessibility, usability, device compatibility.
- [ ] **14 — Security and privacy**
  - [ ] STRIDE threat model, trust boundaries, abuse cases, OWASP API and MASVS controls.
  - [ ] Authentication, RBAC, tenant isolation, least privilege, secrets and encryption.
  - [ ] Data classification, consent, retention, export, deletion, minors, audit logs and supply chain.
- [ ] **G3 — Architecture review and approval**

## D. Agile planning
- [ ] **Phase acceptance**
- [ ] **15 — Backlog refinement**
  - [ ] Prioritize risk and value; split stories; dependencies and estimates.
- [ ] **16 — Sprint planning**
  - [ ] Sprint goal, scope, capacity, acceptance and review plan.
- [ ] **17 — Engineering readiness**
  - [ ] Environments, test data, branch protection, standards, pipelines and ownership.
  - [ ] Definition of Ready: objective, FR/NFR, measurable acceptance, reviewed design, API/DB contracts, UX, security, dependencies, test scenarios, environments and sizing.
- [ ] **G4 — Definition of Ready satisfied**

## E. Test-first engineering
- [ ] **Phase acceptance**
- [ ] **18 — Test strategy and design**
  - [ ] TDD, BDD, ATDD, risk-based applicability and independent expected results.
  - [ ] Unit, component, integration, API, contract, schema, semantic, functional, acceptance.
  - [ ] Regression, smoke, sanity, E2E, database, migration, authorization, security.
  - [ ] Boundary, negative, property-based, fuzz, mutation, concurrency, idempotency.
  - [ ] Load, stress, spike, soak, scalability, resilience, chaos, backup/restore.
  - [ ] Compatibility, accessibility, usability, visual regression, installation, upgrade, offline.
  - [ ] AI evaluation, human-reviewed content correctness and UAT.
  - [ ] Fixtures, test isolation, expected results, RTM and evidence format; justify exclusions.
- [ ] **19 — RED baseline**
  - [ ] Run existing regression and new tests; record actual failures and distinguish harness defects.
  - [ ] Root cause, reproducibility, expected failure and baseline evidence.
- [ ] **G5 — Test design and RED baseline approved**

## F. Development
- [ ] **Phase acceptance**
- [ ] **20 — Implementation**
  - [ ] Minimal correct GREEN implementation; refactor; repeat TDD.
  - [ ] SOLID, modularity, type safety, structured errors/logs, transaction safety, backward compatibility.
- [ ] **21 — Code review and static quality**
  - [ ] Review correctness, architecture, security, maintainability and test adequacy.
  - [ ] Lint, format, types, complexity, SAST, dependency audit, secret scan, SBOM, container scan, coverage and mutation testing where applicable.
- [ ] **G6 — Implementation and code quality approved**

## G. CI and quality engineering
- [ ] **Phase acceptance**
- [ ] **22 — CI pipeline**
  - [ ] PR checks, lint/types, security, unit/component, API/contracts, disposable DB/migrations, integration/regression.
  - [ ] Build, artifact integrity/provenance, required checks, branch protection and evidence retention.
- [ ] **23 — Advanced QA**
  - [ ] Performance, security, resilience, mobile and AI suites.
  - [ ] Proposed targets requiring benchmarking/approval: backend coverage 85%, critical auth 95%, critical acceptance 100%, zero known exploitable critical vulnerabilities.
  - [ ] Warm non-AI p95 500ms, p99 1s; availability 99.9%, errors below 0.1%, crash-free users 99.9%, RTO 60min, RPO 24h.
  - [ ] Zero observed cross-user access/data integrity violations in tested scenarios; document limits and free-tier tradeoffs.

## H. Staging and acceptance
- [ ] **Phase acceptance**
- [ ] **24 — Staging deployment**
  - [ ] Separate dev/QA/staging/production, isolated credentials/data, production-like configuration, artifact promotion.
- [ ] **25 — Real endpoint semantic validation**
  - [ ] Actual HTTPS status, headers, content type, schema, types, nullability, exact business semantics.
  - [ ] Database before/after, ownership, security, idempotency, concurrency, p50/p95/p99, resilience, frontend behaviour and traces.
  - [ ] Record commit, environment, redacted request/response, independent expected result, field assertions, DB effects, verdict and limitations.
- [ ] **26 — UAT**
  - [ ] Representative learners, faculty and institutions; complete journeys, feedback, defect resolution and acceptance.
- [ ] **G7 — Staging and UAT approved**

## I. Production readiness
- [ ] **Phase acceptance**
- [ ] **27 — Operational readiness review**
  - [ ] Capacity, quotas, security findings, migrations, backup and tested restore.
  - [ ] SLOs, error budgets, metrics/logs/traces, alerts, incident runbooks, recovery, rollback.
  - [ ] Privacy, compliance, support, budgets and provider costs.
  - [ ] AI: retrieval, factual grounding, answer keys, prompt injection, hallucination, structured output, fallback, PII, latency and cost.
- [ ] **G8 — Production go/no-go approved**

## J. Android and Google Play
- [ ] **Phase acceptance**
- [ ] **28 — Release candidate**
  - [ ] Package ID, version code/name, signed AAB, Play App Signing, protected upload key.
  - [ ] Production configuration, no debug, target SDK, permissions, compatibility.
  - [ ] Fresh install, upgrade, real Google/phone login, crashes/ANRs, offline/reconnect, TalkBack/text scaling, release notes.
- [ ] **29 — Google Play publishing**
  - [ ] Developer account and identity verification; verify current official requirements and fees.
  - [ ] Listing, screenshots, icon, feature graphic, descriptions.
  - [ ] Privacy policy, Data Safety, content rating, app access, account deletion, target audience/minors, ads, payments and IP rights.
  - [ ] Internal testing, closed testing, optional open testing, account-specific production access eligibility.
  - [ ] G9 release readiness approval before submission.
  - [ ] Submit signed AAB, review, resolve rejections, controlled rollout and verification.
- [ ] **G9 — Google Play release readiness approved (before submission)**

## K. Post-release
- [ ] **Phase acceptance**
- [ ] **30 — Monitoring and improvement**
  - [ ] Business revenue/conversion/acquisition, activation/retention, learning and employment outcomes.
  - [ ] Mobile crashes/ANRs/startup, backend RED/USE metrics, DB health, auth success/abuse, AI accuracy/cost.
  - [ ] Security incidents, customer feedback, DORA metrics, incident reviews, backlog improvements.
- [ ] **G10 — Post-release verification approved**

## Recurring sprint checklist (copy for each increment)
- [ ] Refine and plan; review DoR and architecture.
- [ ] Write applicable tests, establish RED, implement GREEN, refactor.
- [ ] Review PR, run CI, validate staging and actual response semantics.
- [ ] Demonstrate working increment, retrospective, update backlog and evidence.
- [ ] Release only when relevant gates pass.

## Definition of Done (per feature)
- [ ] Business and acceptance criteria satisfied; design/security/privacy reviewed.
- [ ] Coding standards, review, dependency/secret checks; no unresolved critical defects.
- [ ] Applicable tests written; RED understood; unit/integration/regression passed.
- [ ] Real API semantics, DB effects, security, performance and mobile E2E verified as applicable.
- [ ] Docs, observability, migration/rollback, staging acceptance and release approval.
- [ ] Post-deployment smoke passed for released features; otherwise record release pending.

## Traceability and evidence
Each item links BR → FR/NFR → HLD/LLD/ADR → story → acceptance → test → PR/commit → execution evidence → release. Mark complete only with evidence and approval; record owner, date, blocker and justified N/A. A passing CI run alone is insufficient.

## Proposed execution order
Engineering foundation timebox accepted with exceptions (not full gate certification). See [carryover register](sprint-0-carryover.md).
- [ ] Sprint 0A: governance and repository documentation audit.
- [ ] Sprint 0B: business model, BRD, PRD, SRS.
- [ ] Sprint 0C: HLD, ERD, NFRs.
- [ ] Sprint 0D: authentication LLD, threat model, RTM.
- [ ] Sprint 1 reopened; all [exit criteria](sprint-1-exit-review.md) mandatory.
- [ ] Sprint 2: production infrastructure hardening — BLOCKED until complete Sprint 1 acceptance.
- [ ] Sprint 3: multi-exam platform.
- [ ] Sprint 4: career eligibility.
- [ ] Sprint 5: skill passport.
- [ ] Sprint 6: institutions/faculty.
- [ ] Sprint 7: private job readiness.
- [ ] Sprint 8: subscriptions/commercial operations.
- [ ] Sprint 9: integration/UAT.
- [ ] Sprint 10: production readiness/Android release.
- [ ] Sprint 11: Google Play testing/publishing.
- [ ] Continuous operations and improvement.

Current checkpoint: Sprint 0 timebox closed with explicit exceptions; engineering baseline accepted by owner direction. Mandatory stage and gate checkboxes remain evidence-based and unchecked where outstanding. See [exit review](sprint-0-exit-review.md). Existing authentication RED evidence is retained; architecture approval is outstanding. No implementation or release authorized by this checklist alone.
