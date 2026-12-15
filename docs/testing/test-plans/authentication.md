# Authentication test plan — before implementation
Existing RED evidence retained. Reconcile all test expectations with approved LLD before new implementation. 
| ID | Requirement | Test and independent oracle |
|---|---|---|
| T-A01 | AUTH-01 | verified subject → exact 200 body; DB mapping and UUID match |
| T-A02 | AUTH-02 | 16 concurrent service-role calls same UUID, one mapping/user; distinct subject separate |
| T-A03 | AUTH-03 | pre-migration history fixture preserved byte-for-byte; dual token proof; conflict no writes |
| T-A04 | AUTH-04 | missing/malformed/expired/revoked/foreign issuer tokens; exact safe response and zero writes |
| T-A05 | AUTH-05 | provider outage, transport timeout, invalid UUID, duplicate mapping, malformed JSON; sanitized status and body |
| T-A06 | AUTH-06 | real A/B records; unauthorized read/write/export; DB and API ownership assertions |
| T-A07 | AUTH-07 | real Android Google/phone, refresh, logout, account switch, offline and upgrade |
| T-A08 | NFR-03 | execute grants, RLS, secret scan, log redaction, validation echo |
| T-A09 | NFR-01/02 | staging workload ramp/spike/soak, p50/p95/p99/errors, failover |
| T-A10 | NFR-04 | backup restore, migration retry and rollback rehearsal |
| T-A11 | NFR-05 | physical Android accessibility, large text, slow network |
Unit, contract, integration, migration, regression, smoke, property/randomized, concurrency, negative, security, resilience and E2E applicable. Mutation testing candidate for critical validators; no claimed coverage until measured. AI eval not applicable to auth increment, retain regression of AI endpoints. Actual production public smoke read-only; no production registration/load/attack. Evidence: exact SHA/environment, redacted request/response including headers, independent expected values, DB before/after, timing, outcome and limitations. Test IDs are plans, not executed results. Existing mocks must be strengthened for actual grant denial, pre-migration data, authoritative mapping and real A/B records.
