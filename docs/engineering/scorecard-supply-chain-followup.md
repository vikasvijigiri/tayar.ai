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
