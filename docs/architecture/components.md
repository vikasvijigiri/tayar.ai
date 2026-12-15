# Component architecture candidate
Status proposed. HTTP routers call application use cases; use cases depend on domain policies and repository/provider ports; infrastructure adapters implement ports. Composition root wires implementations. Domain code must not import HTTP, database or provider SDKs. Incrementally refactor existing main.py and learner.py without breaking public contracts.
| Component | Ownership | Interface |
|---|---|---|
| Identity | stable identity and lifecycle | resolve, onboard, link, revoke |
| Authorization | policy evaluation | authorize principal/action/resource/context |
| Content | question versions and licences | publish, retire, safe projection |
| Exams | attempts and sessions | create, submit, history |
| Assessments | rubric versions and runs | start, submit, finalize |
| Skills | evidence and profile | append, derive |
| Careers | versioned recommendations | explain fit, gaps and uncertainty |
| Institutions | memberships and cohorts | invite, grant, revoke, assign |
| Commerce | entitlements | grant, expire, reconcile |
| Analytics | scoped projections | authorized metrics |
| Privacy | retention and requests | export, delete, audit |
| AI adapter | optional assistance | bounded hint, validate output |
One use case per transaction; identity provisioning, grading and entitlement mutation atomic. Cross-domain reads via ports; no direct writes into another domain. Default deny authorization at use case boundary. No distributed event bus initially. Durable outbox only when asynchronous delivery required. Error categories: invalid input, unauthenticated, forbidden, missing, conflict, unavailable, integrity failure. Exact schemas and tests in LLD.
