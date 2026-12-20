# Candidate engineering evidence — 2026-12-20

This is a point-in-time register for `82cc4938bf78b8dd2e845324f20a3d526143d7a4` (PR #88), not a promotion approval. Job steps were independently read from GitHub Actions. Pending device jobs are not counted as passes. The currently deployed backend is an older revision.

| Framework | Verified scope/result | Remaining gap |
|---|---|---|
| Opengrep | Run 50560169509, rules and scan passed | Re-run on main |
| Ruff | Audit Python step passed | Re-run on main |
| ESLint | Audit frontend zero-warning step passed | Re-run on main |
| Radon | Complexity/maintainability reports generated | Complexity budget not assessed |
| jscpd | Duplication report generated | Report is not a duplication budget |
| dependency-cruiser | Dependency architecture step passed | Re-run on main |
| Import Linter | Imports step passed | Re-run on main |
| pytest | Backend CI: 667 passed, 2 skipped, 0 failures | Review skips |
| coverage.py | 2171/2355 app lines (92.19%) | Branch coverage unmeasured |
| Jest | 45/45 rendered component tests | Expand function coverage (68.42% within instrumented scope) |
| React Native Testing Library | Same 45 rendered tests | Same scope limitation |
| Maestro | Candidate native workflow in progress | Real report required |
| Appium | Candidate native workflow in progress | Real report required |
| Pixelmatch | Comparator smoke passed | Reviewed device baseline and difference result required |
| Storybook | Web catalog build passed | Native catalog not assessed |
| Android Accessibility Test Framework | Candidate native workflow in progress | Instrumented device result required |
| MobSF | Latest candidate APK workflow in progress | Previous candidate 54/100, not current evidence |
| OWASP ZAP | Local passive baseline step passed with existing reviewed exception | Authenticated isolated scan not verified |
| Bandit | Baseline step passed | Re-run on main |
| OpenSSF Scorecard | Four candidate checks 9.6; full default-branch scan 3.2 on ed8e932 | Full exact main scan after merge |
| Trivy | HIGH/CRITICAL filesystem gate passed | Re-run on main |
| Gitleaks | Redacted full history scan passed | Re-run on main |
| Syft | CycloneDX SBOM generated | Inventory is not a vulnerability gate |
| k6 | 12 local learner journeys, 231 assertions, 0 failures, p95 40.85 ms | Production load unmeasured |
| Perfetto | Candidate native workflow in progress | Reviewed device budgets required |
| GlitchTip | No service proof | Authorized instance and redacted smoke evidence |
| Prometheus | Monitoring CI config/runtime passed | Production integration proof |
| Grafana OSS | Monitoring CI config/runtime passed | Production integration proof |
| Allure Report | Actual JUnit report generated | Re-run on main |
| ReportPortal | No service proof | Authorized instance and ingestion test |
| MkDocs | Strict build passed | Re-run on main |
| OpenProject | No service proof | Authorized instance |
| Backstage | Catalog contract tests passed | Runtime not provisioned |
| Woodpecker CI | No runner proof | Authorized runner and job execution |
| Open Policy Agent | Actual release policy unit tests passed | Protected acceptance with external evidence required |

Sources: [Engineering Audit](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169508), [Dependency audit](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169506), [Backend CI](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169534), [Opengrep](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169509), [Monitoring CI](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169521), [Authenticated performance](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169600), [CodeQL aggregate](https://github.com/vikasvijigiri/tayar.ai/runs/156008851396), [Mobile E2E](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169514), [Android APK](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169524), [Device QA](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169529).

## Governance

GitHub rulesets 29217512 and 29935070 are active. The additional ruleset targets only main with 13 strict status checks. Do not bypass them. Main is the default and only production branch; QA branches are non-production. The existing conditional merge of PR #88 must not be replaced or raced by this follow-up. PR #88 subsequently failed the authenticated-device preflight. The consolidated follow-up PR #95 targets main and retains all candidate commits. Do not merge it before its own required checks pass. No external infrastructure provisioning, secret changes, review approvals, or manual deployments are implied by this record.

## Follow-up mobile coverage remediation (local verification)

Six added learner-visible behavior tests cover published course launch, unavailable course blocking and close, compact empty state, absent retry handler, and welcome/brand presentation. All 51 tests in seven suites pass locally. The six instrumented source files match the candidate Git blob hashes. Local component coverage is 97.43% lines, 97.67% statements, 94.73% functions, and 91.91% branches. This is not full mobile-app coverage and must rerun in GitHub Actions. A 90% global threshold for each of these four categories prevents regressions within the explicitly configured component scope.

## Terminal results for PR #88 and replacement candidate

APK workflow 50560169524 succeeded; ordinary Mobile E2E emulator step succeeded. Actual [native evidence](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169514/artifacts/17338718969) shows Maestro smoke and unauthenticated validation passed (two flows), Appium login/action accessibility assertions passed, instrumented ATF login test passed (1 test), and a Perfetto trace with zero loss. The 13 classified frames were all jank-flagged; only a synthetic startup scenario was measured and the performance budget is not approved. Visual baseline remains pending. Ephemeral test signing is not distribution signing.

[MobSF](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169514/artifacts/17339102225) returned 54/100, zero high findings, zero trackers, 16 warnings (11 code, 4 exported-component manifest, 1 potential secret). No raw secret or class paths were exported. The warning rule inventory shows Expo-related WebView, hash and hardcoded warnings and multiple unattributed minified dependency findings. The remaining risk requires ownership and exploitability review before changing dependencies or Android components; no findings were intentionally suppressed in this follow-up.

[Authenticated device acceptance](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50560169529/artifacts/17339157532) failed at preflight: the exact packaged network resource reference passed validation but the hard-coded original res/xml filename was absent from the optimized APK. The repair resolves the sole resource-table file, rejects ambiguous/unsafe paths, verifies the APK ZIP entry, and checks the actual resource XML with existing strict assertions. Nine local regression tests passed; hosted authenticated acceptance must rerun. No production cleartext or backup changes have been made.

Additional six page-header behavior tests cover different learner sections, completing PageHeader branch coverage. Local total: 57 tests passed, 97.43% lines, 97.67% statements, 94.73% functions and 94.85% branches for the same six instrumented files. All thresholds pass; GitHub must independently rerun.

## PR #95 and consolidated candidate #96

PR #95 candidate 62796950b716df7d3d8b32a457200f6efa1f300f: Engineering Audit verified 57 mobile tests, 97.43% scoped lines, 97.67% statements, 94.73% functions, 94.85% branches. Backend CI verified 667 passed / 2 skipped; dedicated Firestore emulator verified 21 passed. CodeQL aggregate reported no new alerts. [Android APK](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50561544881) passed; [authenticated device QA](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50561544839/artifacts/17339975486) failed preflight after resolving the optimized network policy path successfully: apkanalyzer's XML printer omitted domain character data. The actual compiled XML text must be checked independently. The new validator checks the decoded XML's exact hierarchy and attributes, then uses AAPT2 xmltree output to require the only nonblank text is the exact emulator host under the one domain element. Missing, extra or misplaced text fails closed. Ten local tests passed; a fresh hosted run is required. No production manifest policy was relaxed.

PR #96 also includes the backend attempt-validation refactoring and Radon debt gate. Complexity of the original validator decreased 26 to 16, with the new history helper 11. Fifteen direct regression cases passed both before and after; five gate tests pass against the actual candidate's Radon evidence. Four existing functions above complexity 30 remain explicit debt with no allowed increases; new functions above 30 fail. This is not full backend refactoring or a production readiness claim.
