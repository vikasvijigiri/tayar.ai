# Sprint 0A governance audit
Status: repository changes proposed; owner approval and workflow verification pending.
Baseline: 4fd9d356c3f2b49ac6a71cb1c1f7060944e29e30. Existing documents retained to avoid broken references.
## Inventory and reconciliation
| Existing document | Disposition |
|---|---|
| architecture/ai-caching-and-deduplication.md | Design target; shared Redis not live |
| content/question-source-provenance.md | Preserve; rights unknown, release blocker |
| engineering/auth-acceptance-increment.md | Proposed auth design, not approved |
| engineering/auth-red-baseline.md | Historical run evidence, not latest status |
| engineering/backend-auth-audit-2026-12-11.md | Historical audit; mobile Supabase description predates native Firebase adapter |
| engineering/backend-reliability-standards.md | Existing engineering standard; retain |
| engineering/production-readiness.md | Existing release assessment; link from releases |
| engineering/redis-coordination-adr.md | Proposed ADR; staging dependency |
| firebase-auth-migration.md | Staged migration; reconcile with current native adapter before release |
| mobile-auth-release-checklist.md | Legacy Supabase-specific checklist; not current Firebase release instructions |
| operations/release-readiness-runbook.md | Supabase E2E instructions require Firebase reconciliation |
## Governance gaps
Main ruleset 29217512 active: PR and eight required checks, no required approving review or code-owner review. New governance workflow is not yet a required check. Owner must configure enforcement and verify CODEOWNERS eligibility and private reporting. Existing quality gates have coverage reporting, not a numeric threshold. Do not invent approval or mark architecture complete.
## Evidence
Native Firebase adapter exists in mobile/src/auth/firebase.ts; legacy session module also exists. This does not prove deployed provider configuration. Auth acceptance workflow includes history SQL before provisioning. Historical expanded RED run 49351740801: 187 passed, 14 failed; live public baseline passed; missing provisioning RPC failed DB job. No auth fix authorized.
## Checklist
- [x] Master checklist and documentation hierarchy
- [x] Inventory and initial reconciliation register
- [ ] Full document-content review and reference migration
- [x] Draft issue/PR templates, contribution/security/changelog and CODEOWNERS
- [ ] Verify governance workflow execution and required status enforcement
- [ ] Owner approval and sprint closure

## Follow-up verification
Governance workflow run 49355136271 passed on 28de67921887069d00328011878e8724ca8069df; file-presence check only. Auth acceptance, backend CI and quality gates remain red. Native Firebase calls confirmed in App.tsx. Legacy docs annotated and current draft release checklist added. Full content/reference audit and owner approval remain open. Required-check administration is not exposed by the available GitHub connector; owner action needed.

## Cross-reference audit
All 51 Markdown files under docs at a2836034b519c1f952233b61133b89055169df84 were fetched in three batches and scanned for simple relative Markdown link targets. Two broken links in question-source-provenance.md identified and corrected. Added CI local-link validation (anchors/external links excluded). This is a structural scan, not exhaustive semantic approval. Historical auth docs annotated; remaining full semantic review and owner ruleset approval are not certified.
