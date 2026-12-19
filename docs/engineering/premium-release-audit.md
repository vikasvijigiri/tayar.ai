# Premium release increment — evidence and blockers

Baseline main: ed8e932ec4734c4bb4a1bd43e6c0727844b6344b.
Baseline live API monitor and deployed smoke were successful; mobile CD preview was skipped. These results are not evidence for this branch.
Repository inspected: mobile app, shared tokens/components, catalogue contract, backend catalogue route, engineering readiness and SDLC checklist.

Implemented: shared visual tokens and illustrated mentor banner; shared heading tiles and raised surfaces; course search and details, real catalogue data, no fabricated fallback counts. Existing practice and auth flow retained.

Open: native checkout/provider configuration, product pricing, payment verification/entitlements/refunds, authenticated device acceptance, visual screenshot comparison, external security/physical device and release signing, all still-open SDLC approvals. No release approval or percentage is claimed. Existing framework results must be re-run against this exact candidate. Prior historical framework ratings are not current evidence.

Release gate: no production deployment until current branch CI, staging semantic tests, accessibility and device visual acceptance, payment compliance and verification, signing and owner approval are recorded.

## Integration reconciliation
The original design commit was based on main, which did not contain the engineering-audit refactor. This merge incorporates the audit branch as a second parent and reapplies the theme to its separated screens, preserving its learner identity fixes, native audit tooling and historical evidence. The candidate matrix distinguishes previous audit results from new verification. The branch remains a draft until all checks complete.

## Candidate b3019a1: CI reconciliation

- Engineering Audit Python job: 361 passed, 1 skipped, 72.71% full application coverage (70% floor); [run](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50364711028).
- Quality Gates incorrectly applied full-application coverage to a single Firestore test file (16 passed, 1 skipped, 17.47% coverage). Run the full backend suite in both Quality Gates and Backend CI; retain the same floor.
- Storybook failed in react-docgen's parser on React Native's Flow cast syntax; retain actual component rendering, disable only optional automatic prop extraction, and document preview arguments explicitly. Add premium component stories.
- Android APK, component tests, Opengrep, dependency audit, and Firebase emulator passed on b3019a1. Mobile E2E was skipped. These are historical results, not verification of the next commit.
