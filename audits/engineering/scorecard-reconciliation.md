# Scorecard revision reconciliation

## Verified baseline, 2026-12-18

[Engineering Audit run 50222765323, Scorecard job 154893994534](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50222765323/job/154893994534) executed Scorecard v5.3.0 and returned these **framework-emitted** results:

- Checked-out candidate: `152f6c303aa41afc8cff6df4fc0fd0573cbfe674`
- Scorecard's reported scanned commit: `ed8e932ec4734c4bb4a1bd43e6c0727844b6344b` (independently confirmed as the default `main` branch head)
- Overall Scorecard result: **3.2/10**
- Vulnerabilities: **0/10**, with 18 reported vulnerabilities
- Branch-Protection: 4/10; Code-Review: 0/10; Dangerous-Workflow: 0/10; Dependency-Update-Tool: 0/10; Pinned-Dependencies: 2/10
- Security-Policy: 4/10; Binary-Artifacts, CI-Tests, SAST and Token-Permissions: 10/10 each
- Maintained, CII-Best-Practices, License and Fuzzing: 0/10 each
- Contributors: 3/10; Packaging and Signed-Releases: -1 (not assessed)

The `--repo` invocation did **not** scan the checked-out audit branch. The successful job establishes that the scanner completed, not that its findings passed.

[Dependency audit run 50222765254](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50222765254) on the candidate independently emitted:

- [pip-audit](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50222765254/job/154893994496): “No known vulnerabilities found”.
- [npm audit](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50222765254/job/154893994549): “found 0 vulnerabilities”.

These are candidate dependency-audit results, **not** proof that the default-branch Scorecard finding is resolved. Different scanners and manifests can also yield different findings for the same commit.

## Verified candidate scan, 2026-12-18

[Engineering Audit run 50226935607, Scorecard job 154907585267](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50226935607/job/154907585267) produced candidate and repository artifacts separately. The candidate summary validated both the scanned revision and candidate SHA as `5264cad34f692f258d500b8595cdb7b852867434` (`revision_matches_candidate=true`).

| Selected check | Scorecard v5.3.0 result | Exact scanner assessment |
| --- | --- | --- |
| Dangerous-Workflow | 10/10 | No dangerous workflow patterns detected |
| Pinned-Dependencies | 5/10 | Dependencies not pinned by hash detected |
| Security-Policy | 4/10 | Security policy file and disclosure text present; linked content missing |
| Vulnerabilities | 0/10 | 17 existing vulnerabilities detected |

The emitted selected-check aggregate is **5.3/10**. It is not comparable to the full repository aggregate 3.2/10. The scanner's successful execution is not a finding-free security result.

All 17 vulnerability findings in this artifact are Python advisories, represented by PYSEC identifiers (the prior default-branch npm semver advisory was not reported for this candidate). Direct candidate dependency audits passed, but direct resolved-environment results do not establish that all permitted versions in the source requirements are safe; the Scorecard Python findings remain unresolved pending manifest reconciliation and a new exact-revision scan.

### Pinning evidence and work remaining

The scanner emitted these exact pin counts for the candidate:

| Dependency category | Pinned | Detected |
| --- | ---: | ---: |
| GitHub-owned actions | 76 | 76 |
| Third-party GitHub actions | 4 | 4 |
| Download-then-run | 0 | 3 |
| pip commands | 0 | 14 |
| npm commands | 11 | 16 |

The report flagged these locations; line numbers refer to the scanned candidate, not a later revision:

- **Download-then-run:** `.github/workflows/mobile-cd.yml:86`, `.github/workflows/mobile-e2e.yml:175`, and `.github/workflows/physical-android.yml:50`. Replace network installer execution with a reviewed versioned release artifact and independently verified SHA-256 (or an equivalent immutable, verified distribution). Validate the installer and existing device workflows; never substitute a fabricated digest or disable verification.
- **pip commands:** `.devcontainer/post-create.sh:6,7`; `.github/workflows/backend-ci.yml:59`; `.github/workflows/engineering-audit.yml:19,248`; `.github/workflows/fast-feedback.yml:57`; `.github/workflows/firebase-emulator.yml:26`; `.github/workflows/mobile-e2e.yml:172`; `.github/workflows/monitoring-ci.yml:21`; `.github/workflows/quality-gates.yml:41,42,43`; `.github/workflows/security.yml:18`; `.github/workflows/staging-load-test.yml:34`. Generate fully resolved lock requirements with verified package hashes per supported runtime/platform and enforce hash checking, including bootstrap tooling. Audit both locks and installed dependencies; rerun all affected workflows. Version bounds or top-level version pins alone do not establish verified transitive integrity.
- **npm commands:** `.github/workflows/engineering-audit.yml:53,85,153` and `.github/workflows/mobile-e2e.yml:181,233`. Move ad hoc audit/driver/tool installation to dedicated committed lockfiles where practical, enforce npm ci and existing lock integrity, and retain test-tool/runtime separation. Validate Appium and native execution with the exact locked tools.

The next security-policy iteration links authoritative private-reporting documentation and the repository advisory page; the reporting channel still needs owner confirmation. Do not assume a later Scorecard value until new CI runs.

## Evidence separation

Keep the repository-level scan to capture history and current repository configuration. Also run a separate Scorecard invocation for the exact candidate SHA and selected commit-aware checks:

```bash
set -euo pipefail
export CANDIDATE_SHA="$(git rev-parse HEAD)"
# For a same-repository PR use the actual head SHA, not its synthetic merge
# commit, when appropriately labelling results.
mkdir -p audit-reports/engineering

docker run --rm -e GITHUB_AUTH_TOKEN ghcr.io/ossf/scorecard:v5.3.0 \
  --repo=https://github.com/vikasvijigiri/tayar.ai \
  --commit="$CANDIDATE_SHA" \
  --checks=Dangerous-Workflow,Pinned-Dependencies,Security-Policy,Vulnerabilities \
  --format=json --show-details > audit-reports/engineering/scorecard-candidate.json

python3 audits/engineering/scorecard_evidence.py \
  --scope candidate --repository vikasvijigiri/tayar.ai --candidate-sha "$CANDIDATE_SHA" \
  --input audit-reports/engineering/scorecard-candidate.json \
  --output audit-reports/engineering/scorecard-candidate-summary.json
```

The candidate scan's raw aggregate covers only the selected checks. It must not be numerically compared to the full repository aggregate. Source-only assessment does not replace the repository-level governance checks. The summary validates the scanned revision, repository, scanner version and check set, but does not itself clear findings. A check of -1 remains non-assessed; a score below 10 remains visible. Scanner error or candidate SHA mismatch is not a pass.

A fork PR may not expose its exact SHA through the base repository. In that case skip the remote candidate scan explicitly: do not re-label the default-branch report.

## Closing the findings

| Finding | Candidate evidence and remaining work |
| --- | --- |
| Dependency-Update-Tool | `.github/dependabot.yml` already schedules pip, npm and GitHub Actions. Dependabot requires its configuration on the default branch; verify actual update PR creation after merge. |
| Dangerous-Workflow | Candidate mobile CD uses a trusted main ref and checks the expected workflow revision. Candidate 5264cad scored 10/10; revalidate after subsequent edits and rescan the default branch after release acceptance/merge. |
| Pinned-Dependencies | Candidate 5264cad has all reported action dependencies pinned, but installer and package-command pinning findings remain (see exact scan above). Do not mark the whole check resolved. |
| Vulnerabilities | Reconcile candidate OSV/Scorecard findings against dependency manifests and direct audits. If a finding still applies, update and test the dependency; do not exclude findings just because another scanner is green. Re-run default-branch Scorecard after an approved merge. |
| Branch-Protection, Code-Review | Repository settings and authentic independent reviewer approval; cannot simulate approval or infer it from a checked-in CODEOWNERS file. Require an authorized owner decision and eligible independent reviewer before changing rules to avoid locking out a solo maintainer. |
| Security-Policy | Candidate policy is being expanded with authoritative reporting references. Owner must still confirm actual private reporting channel and support commitments. Do not invent an SLA or private email. |
| License, CII-Best-Practices | Owner must decide on licensing and truthful badge application. This project need not be made publicly licensed just to improve a metric. |
| Maintained, Contributors, Fuzzing, Packaging, Signed-Releases | Repository history, genuine participation, supported fuzzing service, and intentional public packaging/release decisions; do not manufacture activity or releases for a better score. |

References: [Scorecard v5.3.0 CLI source](https://github.com/ossf/scorecard/blob/v5.3.0/options/flags.go), [official check definitions](https://github.com/ossf/scorecard/blob/v5.3.0/docs/checks.md), [Dependabot configuration scope](https://docs.github.com/en/code-security/concepts/supply-chain-security/about-the-dependabot-yml-file).

## 2026-12-19 IST — exact latest comparison and immutable audit tools

[Run 50370547478, Scorecard job 155395989011](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50370547478/job/155395989011) scanned candidate e4d69733afec5172f8ed60b069d67099710e1146: aggregate 9.1/10 selected checks, Dangerous-Workflow 10, Pinned-Dependencies 5, Security-Policy 10, Vulnerabilities 10. The previous ac2f5c5 scan emitted 9.3 with pinning 6. The new private visual-suite dependency installation added a duplicate package-install command; it is consolidated in this increment. The exact cause of the numeric change must still be checked in detailed scan output, not inferred solely from timing.

Default main ed8e932ec4734c4bb4a1bd43e6c0727844b6344b remained 3.2. The candidate is not merged. The GitHub integration cannot read branch-protection configuration (403); repository settings have not been changed.

Seven audit container images now use immutable registry digests copied from successful pulls in that exact run, preserving the tested image versions rather than selecting unknown new ones. Dependabot now covers the Storybook and Python engineering tool manifests as well. These changes require a fresh scan; pinning all container images does not imply all package installations are hash-locked. Keep registry digest updates reviewed and automated where supported; do not let security-tool images stagnate.

| Container tag | Verified previous pull digest |
| --- | --- |
| ghcr.io/ossf/scorecard:v5.3.0 | sha256:291396d3e1891c89b892fc1bf3ce7b879bc5ed32f81175296010af951cda1f58 |
| ghcr.io/gitleaks/gitleaks:v8.28.0 | sha256:cdbb7c955abce02001a9f6c9f602fb195b7fadc1e812065883f695d1eeaba854 |
| anchore/syft:v1.38.0 | sha256:825cad3a952c87676a6d07e9a3bb05ac9c401d598360070e970aa46d54c1727e |
| aquasec/trivy:0.67.2 | sha256:e2b22eac59c02003d8749f5b8d9bd073b62e30fefaef5b7c8371204e0a4b0c08 |
| openpolicyagent/opa:1.10.1 | sha256:4715d0574ca2f8c5ecd65b4e5b0833a53aea0f79c31e52a93972b104bbd614fd |
| grafana/k6:1.4.2 | sha256:3656673de3f30424e8ebcfa46acd9558d83b6a43612d0f668ffeac953950c6c7 |
| ghcr.io/zaproxy/zaproxy:stable | sha256:d0fa70b1d435b883ed66ab97f8b50a5406dc75e9fbaeef80a8884293c8f9437c |

Owner-dependent tasks: enforce PR reviews and status checks through GitHub rules; designate a genuinely independent reviewer; enable private vulnerability reporting and dependency security updates; choose a license only if appropriate for this commercial product; maintain real releases, signed artifacts and fuzz testing; re-scan main after accepted merge. Never fabricate contributors, reviews, badges, activity or release provenance for a higher score.
