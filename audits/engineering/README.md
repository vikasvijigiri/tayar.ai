# Engineering framework integration

The workflow runs report-only baseline audits independently, preserving failure and skipped states. It does not publish raw secret reports or mark a configured tool as verified. Dependency installations for new audit tools use explicit versions where practical, with follow-up lockfile and image digest pinning required. No third-party SaaS accounts are required for this initial CI baseline.

See inventory.json for all 35 tools. Device tools require an APK, device and deterministic fixtures; server tools require dedicated hosting and credentials. Pixelmatch needs approved screenshots; OPA is unit-tested but not yet wired into protected production promotion. ZAP and k6 target only an ephemeral local API in CI. Scorecard runs locally in CI against the public repository with read-only access. Allure generation uses JUnit from the backend; it is not an authenticated mobile report.

Reports are sanitized or kept as internal job output; never publish secrets, matched source, private dependency details, or user data. New tools are not a substitute for full release acceptance.
