# Authentication test review — Sprint 0
Inspected test_auth_acceptance_contract.py, test_auth_onboarding_positive.py, test_auth_link_contract.py, auth_db_acceptance.py and auth_staging_e2e.py at 13b2d9c2fb4c062a3a9aff53856b165117588498.
- Client-supplied ID test permits 401 or 422 and does not enforce no DB effects. Define validation precedence and exact sanitized response, use verified token and spy on writes.
- Onboarding error tests assert detail type rather than exact message; upstream 500 currently expects 502 while LLD distinguishes unavailable vs malformed result. Resolve contract and add timeout/invalid JSON cases.
- Link test equates legacy provider subject with app UUID. Add separate subject and mapped UUID fixture, verify authoritative mapping lookup, reject wrong returned ID.
- DB runner executes as postgres; use actual service_role and assert actual denied invocations for anon/authenticated, distinct subjects, rollback/no orphan on failure, pre-migration history fixture.
- Staging script checks distinct stable IDs but not actual record isolation, only blocks one production hostname. Require approved staging identity/allowlist and revision before writes; A/B record tests and DB effects, physical Android login/logout/refresh. 
No tests modified or executed in this review. Reconcile after design approval; establish new RED evidence before production implementation.
