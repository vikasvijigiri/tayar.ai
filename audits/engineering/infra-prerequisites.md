# Remaining service integrations

GlitchTip: dedicated service, database, Redis or supported queue, retention policy and SDK DSN. Validate scrubbed synthetic crash before production.
ReportPortal: dedicated service and database, scoped project token, JUnit ingestion and verified report retrieval.
Backstage: catalog service, authentication, read-only repository integration and deployment links; avoid unrestricted tokens.
OpenProject: dedicated service, database, project and authorized work-package integration.
Woodpecker: server, repository OAuth application and isolated runners; do not execute untrusted PRs with production credentials.
These are prerequisites, not installed services. No paid infrastructure is created by this change.
