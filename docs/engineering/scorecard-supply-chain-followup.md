# Full Scorecard supply-chain improvement follow-up

The actual full default branch report [50562817920](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50562817920/artifacts/17339822190) scanned ed8e932 and scored 3.2/10. Its exact candidate ccdbf5f scanned separately scored 9.6 on four checks. Pinned dependencies scored 8/10; three pip commands and five npm commands were flagged, while all 92 GitHub Action references were pinned. The candidate already contains Dependabot configuration that has not yet reached default main.

## Implemented

- Devcontainer installs the existing verified CPython 3.12 Linux x86_64 dev lock. Unsupported architecture fails rather than installing unpinned packages.
- Four independent npm toolchain locks with integrity for every resolved package (292 engineering, 1 Allure, 839 Appium including UIAutomator2, 700 mobile/component toolchain). Actual [resolver run 50563423550](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50563423550/artifacts/17340451060) emitted the locks. CI uses npm ci, not ad hoc tool installation. Appium uses the local locked project driver resolution with APPIUM_HOME unset.
- Perfetto and transitive protobuf Linux CPython 3.12 wheel SHA-256 lock from the actual resolver; verify direct pin and install with --require-hashes.
- New audit-toolchain-dependencies job scans all four lockfiles including dev/test dependencies and rejects high/critical findings. Resolve any found advisories rather than hiding them.
- Genuine fast-check property tests (1,000 arbitrary JSON inputs across API validators, 1,000 question strategy payloads, 500 answer-key leakage cases), locked to 3.23.2. A real regression is fixed: coercing arbitrary strategy objects could accept arrays such as ["baseline"] or throw instead of rejecting invalid data. Existing contract script fails before the fix and passes after. Hosted property tests remain to be verified.
- Copyright notice retains proprietary ownership and grants no public source license; third-party licenses remain applicable. Dependabot now covers the new manifests.

## Not claimed fixed by this commit

All four prior candidate security checks and a new full default-branch scan must rerun. No promise of a specific aggregate score: repository age, actual independent code review history, contributor diversity, branch-protection review requirements, external OpenSSF project qualification, and signed releases are separate metadata or lifecycle signals. Do not fabricate them or change the private license merely to achieve an open-source score. Existing branch protections remain enforced. Production signing and release acceptance remain separate requirements.

## Iteration after finding newly visible vulnerabilities

The first locked candidate 343346e scored 7.3/10 across four checks (Pinned-Dependencies 10, Dangerous-Workflow 10, Security-Policy 10, Vulnerabilities 0). Trivy exposed 98 high/critical advisory instances in Appium's old graph and one in engineering picomatch. Resolver 50564086557 upgraded Appium to 4.1.0 and UIAutomator2 to 10.8.8 and overrode dependency-cruiser's picomatch to 4.0.7. The actual resolver npm audit reported zero Appium vulnerabilities and zero high/critical engineering vulnerabilities. Full Trivy/Scorecard and real Android compatibility must be verified; no findings are suppressed.

Prior candidate #96 failed authenticated backend startup after passing packaged manifest preflight. The isolated diagnostic run confirmed RuntimeError in require_isolation; permit CLI-injected JSON only for the exact demo project as the performance harness already does. Reject malformed or alternate config and credentials. This is QA-only; no production authentication policies changed.
