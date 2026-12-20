# Required PR status checks

The existing active main ruleset (29217512) contains eight status checks. Preserve them and add the following supplemental checks only through authorized repository administration:

- Backend tests and dependency audit
- Mobile typecheck, smoke tests and Android bundle
- component-tests
- frontend
- python
- supply-chain (trivy)
- supply-chain (opa)
- supply-chain (syft)
- supply-chain (gitleaks)
- Backend contracts
- Mobile source contracts
- governance
- local-api

Quality Gates and Fast feedback now run on every PR rather than filtering by changed paths, so a documentation-only PR can still satisfy the additional required checks. The Engineering Audit and Documentation governance workflows already run on every PR. This increases CI execution frequency deliberately. Do not add label-dependent Android E2E or APK jobs as unconditional branch checks until they have a reliable always-run gate. They remain production release requirements.

The original main ruleset remains in force. The additional ruleset is not installed by a Git commit. An administrator must import or configure it and verify check names against the latest PR. Do not require independent approval before an eligible independent reviewer is available. Do not weaken existing protections to resolve a blocked check.
