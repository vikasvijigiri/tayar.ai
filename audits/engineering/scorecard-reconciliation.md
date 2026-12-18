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
| Dangerous-Workflow | Candidate mobile CD uses a trusted main ref and checks the expected workflow revision. Rescan the actual exact candidate and then the default branch after release acceptance/merge. |
| Pinned-Dependencies | Candidate actions use pinned commits. Remaining package/image/installer pinning must be evaluated against the exact candidate report; do not mark the whole check resolved. |
| Vulnerabilities | Reconcile candidate OSV/Scorecard findings against dependency manifests and direct audits. If a finding still applies, update and test the dependency; do not exclude findings just because another scanner is green. Re-run default-branch Scorecard after an approved merge. |
| Branch-Protection, Code-Review | Repository settings and authentic independent reviewer approval; cannot simulate approval or infer it from a checked-in CODEOWNERS file. Require an authorized owner decision and eligible independent reviewer before changing rules to avoid locking out a solo maintainer. |
| Security-Policy | Candidate security reporting policy exists; owner must confirm actual private reporting channel and support commitments. Do not invent an SLA or private email. |
| License, CII-Best-Practices | Owner must decide on licensing and truthful badge application. This project need not be made publicly licensed just to improve a metric. |
| Maintained, Contributors, Fuzzing, Packaging, Signed-Releases | Repository history, genuine participation, supported fuzzing service, and intentional public packaging/release decisions; do not manufacture activity or releases for a better score. |

References: [Scorecard v5.3.0 CLI source](https://github.com/ossf/scorecard/blob/v5.3.0/options/flags.go), [official check definitions](https://github.com/ossf/scorecard/blob/v5.3.0/docs/checks.md), [Dependabot configuration scope](https://docs.github.com/en/code-security/concepts/supply-chain-security/about-the-dependabot-yml-file).
