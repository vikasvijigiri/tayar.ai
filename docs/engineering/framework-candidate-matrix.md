# 35 engineering frameworks — candidate evidence register

Integrated from the previously separate audit branch `58c31dc4e91fdcc002dec8670fda17ab397049bb`. Historical results are preserved; none constitutes verification of this combined candidate. All must rerun against the candidate SHA, with external service and hardware prerequisites satisfied. No invented percentages or releases.

| # | Framework | Historical status on audit branch | Candidate |
|---:|---|---|---|
| 1 | Opengrep | verified | Requires fresh evidence |
| 2 | Ruff | verified | Requires fresh evidence |
| 3 | ESLint | verified zero-warning ESLint gate on 152f6c3 | Requires fresh evidence |
| 4 | Radon | verified | Requires fresh evidence |
| 5 | jscpd | verified | Requires fresh evidence |
| 6 | dependency-cruiser | verified | Requires fresh evidence |
| 7 | Import Linter | verified | Requires fresh evidence |
| 8 | pytest | verified 361 passed, 1 skipped on 5264cad; Firebase emulator acceptance 17 passed | Requires fresh evidence |
| 9 | coverage.py | verified 72.71% full-app line coverage on 5264cad; 70% regression gate passed | Requires fresh evidence |
| 10 | Jest | verified 19 rendered component tests on 5264cad | Requires fresh evidence |
| 11 | React Native Testing Library | verified 19 rendered component tests on 5264cad | Requires fresh evidence |
| 12 | Maestro | verified unauthenticated smoke and input validation on 152f6c3; dedicated staging acceptance not run | Requires fresh evidence |
| 13 | Appium | verified native login assertions on 152f6c3 | Requires fresh evidence |
| 14 | Pixelmatch | verified comparator and real candidate screenshot on 152f6c3; reviewed-baseline enforcement implemented, baseline approval pending | Requires fresh evidence |
| 15 | Storybook | isolated Storybook web catalog build verified in CI on 5264cad; native-device Storybook not verified | Requires fresh evidence |
| 16 | Android Accessibility Test Framework | real instrumented ATF login test implemented; new device run pending | Requires fresh evidence |
| 17 | MobSF | scan executed on 152f6c3 (score 43, high findings certificate/manifest); candidate signing and SDK remediation pending rescan | Requires fresh evidence |
| 18 | OWASP ZAP | verified local passive baseline with documented exception; authenticated scan pending | Requires fresh evidence |
| 19 | Bandit | verified | Requires fresh evidence |
| 20 | OpenSSF Scorecard | 5264cad candidate selected score 5.3/10 (workflow 10, pins 5, policy 4, vulnerabilities 0); repository main score 3.2/10; direct pin and reporting guidance remediation awaiting rescan | Requires fresh evidence |
| 21 | Trivy | verified | Requires fresh evidence |
| 22 | Gitleaks | verified | Requires fresh evidence |
| 23 | Syft | verified | Requires fresh evidence |
| 24 | k6 | verified health benchmark | Requires fresh evidence |
| 25 | Perfetto | verified trace collection on 152f6c3; scheduler/FrameTimeline analyzer implemented, new run and approved performance budget pending | Requires fresh evidence |
| 26 | GlitchTip | server prerequisite | Requires fresh evidence |
| 27 | Prometheus | verified CI runtime; production pending | Requires fresh evidence |
| 28 | Grafana OSS | verified CI runtime; production pending | Requires fresh evidence |
| 29 | Allure Report | verified report generation | Requires fresh evidence |
| 30 | ReportPortal | server prerequisite | Requires fresh evidence |
| 31 | MkDocs | verified | Requires fresh evidence |
| 32 | OpenProject | server prerequisite | Requires fresh evidence |
| 33 | Backstage | 5-entity catalog source descriptor and validation verified in CI; Backstage runtime not provisioned | Requires fresh evidence |
| 34 | Woodpecker CI | runner prerequisite | Requires fresh evidence |
| 35 | Open Policy Agent | trusted run evidence collector tests passed on 5264cad; 12/13 OPA tests passed; fixture correction pending rerun; protected release enforcement and rollback evidence pending | Requires fresh evidence |

Production promotion requires the existing OPA evidence gate and owner-approved SDLC exit criteria; report-only results do not equal acceptance.
