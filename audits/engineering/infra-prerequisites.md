# External engineering service integrations

These services require a separately authorized runtime and identity. Repository source contracts and local validation are not evidence of live installation, ingestion or production delivery. No paid or permanent infrastructure is provisioned by this change, and no service credentials belong in repository files, application bundles or CI artifacts.

| Integration | Repository-level preparation | External prerequisite and acceptance evidence |
| --- | --- | --- |
| GlitchTip | Existing monitoring stack is independent of error tracking. | Dedicated service, database, supported queue, retention/PII policy, separate nonproduction project and SDK DSN. Accept only after a synthetic scrubbed exception arrives with the exact candidate version and no user/OTP/token data; verify access controls and retention. Never send production errors to an unapproved endpoint. |
| ReportPortal | Engineering Audit exports backend JUnit and Allure; these are source evidence, not imported launches. | Dedicated service/database, scoped project token, approved import integration, scrubbed test report and restricted retention. Accept only after an authorized **nonproduction** import, successful launch lookup and matching test outcomes/run ID/candidate SHA. Failed uploads must remain failed, not green. |
| Backstage | Root `catalog-info.yaml` registers the system, API, Android client, and Firebase resources as experimental source descriptors; local relationship validation is available. | Authorized catalog deployment, authentication, read-only repository integration, and an owner identity provider that resolves `user:default/vikasvijigiri`. Import the proposed revision, confirm all five entities and dependency edges, verify links and owner resolution, and capture catalog evidence. No runtime import claimed. |
| OpenProject | Existing governance and engineering inventory remain source of truth. | Dedicated service/database, project, scoped authorized work-package integration. Map issues to existing engineering tasks; avoid duplicate work packages by unique source issue identifier. Confirm test project creation/update/readback before enabling synchronization; do not change external task state without authorization. |
| Woodpecker | Existing GitHub Actions remain the authoritative CI. | Server, approved repository OAuth app and isolated agents. Authenticate with least privilege; isolate untrusted PR execution from all production credentials. Validate a candidate commit using a disposable runner, compare real outcomes to existing CI, then decide whether there is a business reason to run both systems. |
| Prometheus / Grafana | Existing repository Compose and provisioned dashboard configuration is verified in Monitoring Config CI. | Approved persistent/continuously reachable runtime, restricted admin endpoints, authenticated metrics where required, and operational retention/alert receiver. Verify scrape target freshness, candidate revision, sample query and a synthetic alert delivery. Do not equate a local CI stack with production uptime. |

## Backstage local preflight

```bash
python3 audits/engineering/validate_catalog.py catalog-info.yaml
python3 audits/engineering/test-catalog.py
```

PyYAML is provided by the engineering audit Python dependencies. The validator checks the candidate descriptor shape, allowed repository links and cross-entity references. It does not run a Backstage server or implement the complete upstream schema. Register the descriptor in a permitted test Backstage instance (use the candidate branch URL or exact SHA); live import and catalog UI checks are separate acceptance criteria.

See [Backstage descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/) and [Scorecard reconciliation](scorecard-reconciliation.md). Escalate external provisioning or authorization decisions to the owner rather than declaring a service integration complete prematurely.
