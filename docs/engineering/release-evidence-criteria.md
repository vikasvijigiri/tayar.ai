# Release evidence criteria

Release acceptance requires exact-revision evidence, not an inventory of installed tools. Overall OpenSSF Scorecard target is strictly greater than 9 on the default branch; selected candidate checks are reported separately. No scan failure, skipped required test, or missing artifact counts as a pass.

| Area | Required evidence |
| --- | --- |
| Code | Ruff, ESLint, Radon, jscpd, dependency-cruiser, Import Linter, Opengrep |
| Tests | pytest, coverage.py (90% application lines required for release; manually dispatch Engineering Audit with `require_release_coverage=true`), Jest, React Native Testing Library, Firebase emulator |
| Native | persistently signed exact-main production APK, independent provenance/certificate/checksum verification and fresh emulator installation, final merged least-privilege manifest, Maestro, Appium, reviewed Pixelmatch baselines, Storybook, Android Accessibility Test Framework |
| Security | MobSF, authenticated OWASP ZAP, Bandit, CodeQL, Scorecard, Trivy, Gitleaks, Syft |
| Performance | k6 representative authenticated workload, Perfetto device trace against approved budgets |
| Operations | GlitchTip, Prometheus, Grafana, restore and rollback exercises |
| Governance | Allure, ReportPortal, MkDocs, OpenProject, Backstage, Woodpecker, OPA |

External service prerequisites and independent review remain explicit blockers; do not fabricate evidence. Owner must approve licensing, actual disclosure channel and reviewer policy. The CPython 3.12 Linux x86-64 backend and engineering test environments and isolated pip-audit scanner now have SHA-256 wheel locks; vulnerability checks target the resolved versions rather than freshly resolving direct requirements. The Scorecard report for each candidate is still required separately.
