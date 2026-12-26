# Two-branch release governance

Status: migration in progress; this document does not assert that GitHub rulesets or branch cleanup have been applied.

## Permanent branches

- `main`: sole production source. Protected; no force-push or deletion. All applicable required checks must succeed before promotion, including backend, mobile, security, and release gates. Confirm the exact deployed revision, health, hosted authentication canary, and production-signed APK separately.
- `develop`: permanent isolated QA synchronization source. It must be at the same commit as `main` or an ancestor no more than two first-parent release commits behind. Protect against deletion, force-push and divergent changes. After each accepted main merge, fast-forward develop to the verified main SHA; do not squash or create develop-only merge commits. Never use production credentials or launch a production deployment from this branch.
- `work/next`: the only permitted transient human-work branch after migration. One coherent reviewed batch at a time, PR to `main` from the synchronized baseline. Reuse it only after the previous PR is merged and its head is preserved; do not force-push. Parallel work must be isolated until a reviewed batch is ready. Only merge after all applicable exact-candidate CI checks pass.

## Migration gates

1. Inventory every branch and open PR with exact tips. Compare against current main, checking semantics as well as ancestry and file hashes. Protect design references and current UI behavior, security fixes, tests, and deployment evidence. Never wholesale merge superseded historical branches.
2. Land verified improvements through reviewable PRs to main; preserve remaining useful but not production-ready work on the transient branch or a verified private recoverable archive. Defer or discard incompatible updates with an explicit reason. Preserve divergent branch history in a verified private recoverable archive before deletion; no public archive of potentially sensitive history.
3. Redirect any remaining isolated QA workflow or suspended service branch references to develop without changing its environment isolation or enabling production access. Confirm no open PR or deployment relies on each branch before deleting it.
4. After protection of both permanent branches is verified, enable automatic deletion of merged transient heads. Restrict creation to exactly main, develop, and work/next using GitHub repository rules; keep main's existing required checks and no-bypass protections. Verify effective rules with owner-authorized GitHub settings access. Do not allow automation to silently bypass the branch cap. The protected develop update mechanism must allow authorized fast-forwards from main, never divergent changes. Do not use a develop merge commit merely to satisfy a PR rule.
5. Serialize dependency updates into work/next. Keep vulnerability alerts, dependency auditing, and urgent security remediation. If automatic version PRs would violate the cap, stop their branch creation only when the serialized replacement process exists; separately account for security update PRs.
6. Confirm exactly two remote branches at idle and at most three during active development. Retain closed PR evidence and release tags/artifacts; never remove the current active deployment or rollback evidence as part of branch cleanup.

## Acceptance

Branch counts and CI status must be observed from GitHub, not inferred from documentation. The read-only Permanent branch synchronization workflow checks ancestry and a two-first-parent-commit limit on candidate main merges, permanent branch pushes, and a daily schedule. This is a conservative bound (a normal merge or squash counts as one; additional direct main commits also count). It reports violations; it is not itself a GitHub ruleset or an automatic branch writer. Owner-authorized ruleset enforcement is still required. Render must report the expected main revision live; a successful build or old deployment does not establish hosted acceptance. New permanent signing or provider credentials are not part of this migration.
