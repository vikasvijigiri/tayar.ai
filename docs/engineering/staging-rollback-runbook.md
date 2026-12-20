# Isolated staging deployment rollback observation

## Scope and hard safety boundary

This is an operational **source-revision rollback rehearsal**, not an instruction to deploy production and not a database restore. The only allowed target for the observer is the manually deployed free Render service `tayar-ai-qa`, `srv-dcj6upuc6qcc73agu1hg`, `https://tayar-ai-qa.onrender.com`, from the `qa/staging-candidate` branch of `vikasvijigiri/tayar.ai`. Never use `tayar-ai-api`, `main`, production credentials, or production data. Do not upgrade the service, change other services, enable auto-deploy, create extra resources, or consume paid quota. Provider metadata, not naming conventions alone, must verify the service ID, repo, branch, URL, plan, manual deploy and suspension state. Keep the QA service suspended outside authorized work. The configured `/health` is **liveness only**, not Firestore readiness.

- `manual_source_redeployment`: Render API or an explicit manual deploy rebuilds the previous Git commit. This is a real rollback of the source revision, not evidence the previous artifact was reused byte-for-byte.
- `render_native_artifact_rollback`: Render reports provider trigger `rollback`. Its underlying retained artifact is selected by Render; where the provider exposes a build ID for both deploys, mismatched IDs fail. Consult [Render rollback behavior](https://render.com/docs/rollbacks) before using this operation, including which settings are reused. Render's API rollback does not turn off auto-deploy. Keep manual deploy configured.
- `database_restore`: neither operation restores Firestore or any database state. Data restore with separate, representative synthetic fixtures, deletion/erasure consistency, and operator-approved recovery objectives is separately required. An application rollback must be compatible with any migrations that took place; never assume rolling back code undoes data mutations.

## Before rehearsal

1. Independently verify this staging service is not production and that its Firebase project and datastore are different from production. In particular, its independently approved QA and production Firebase identifiers must be distinct. Keep AI and commerce disabled. With a credential-free stage, exercise only liveness/identity/config. A 503 from `/health/ready` is an expected fail-closed state but **does not establish a previous known-good application revision**.
2. Record the baseline and candidate immutable 40-character Git commits, test status, candidate source, exact provider deploy IDs, timestamps, and current branch head. Confirm the service has a successful live baseline. Check free quota and deployment impact before each action.
3. Prepare a dedicated, appropriately scoped read-only Render token for the approved staging service (read service and deploy metadata), approved by the owner and provided through a protected environment; never copy the production deployment credential into this observer. Do not pass the token to HTTP probes or into command arguments, logs, Git, or a result artifact. If no such access can be established, use the service connector or dashboard with operator access; the CLI cannot be claimed to have actually executed. See [retrieve-service](https://api-docs.render.com/reference/retrieve-service), [list-deploys](https://api-docs.render.com/reference/list-deploys), and [retrieve-deploy](https://api-docs.render.com/reference/retrieve-deploy).
4. If an approved QA Firebase project is configured, set `QA_FIREBASE_PROJECT_ID` and `PROD_FIREBASE_PROJECT_ID` via independently verified configuration (they must not match). The observer refuses to probe readiness if the public config reports an unexpected nonempty project. Otherwise keep the credential-free service and omit both project variables. `/health/identity` is required before and after each phase's read-only public probes.

## Observe the rehearsal live

Run the following observer on an operator-controlled trusted checkout. It never triggers a deploy, updates a branch, modifies any data, or follows redirects. It only performs TLS GET requests to the exact provider API or approved QA endpoint. It emits a sanitized operational report only after verification; no caller-supplied `passed` flag, HTTP payload or provider JSON can be ingested.

```bash
# RENDER_STAGING_READ_TOKEN is securely injected; never echo it.
python3 audits/engineering/observe-staging-rollback.py \
  --mode live-watch --previous-sha "$BASELINE_SHA" --candidate-sha "$CANDIDATE_SHA" \
  --timeout-seconds 1200 --poll-seconds 10 --output staging-rollback-observation.json
```

1. Wait for `Verified live baseline`. In the isolated QA service only, manually deploy the exact candidate via the approved branch or immutable provider commit selection; do not move `main`.
2. Wait for `Verified live candidate`. Preserve actual validation results and separately decide to restore the baseline. Use an authorized native provider rollback to the verified previous deploy if available. If only a source rebuild is possible, restore the isolated QA branch to its exact baseline using the recorded head lease and trigger a fresh manual/API deploy. Do not call a source rebuild a native artifact rollback.
3. The observer waits for a live restored deploy, verifies three consecutive distinct baseline → candidate → baseline deploys with chronological nonoverlapping times, checks historical `deactivated` statuses and actual live restore, checks each selected deploy detail against the provider history, checks exact HTTPS HTTP identities, liveness and the readiness response, and checks that the deployed revision did not change during the observations. An unexpected successor, duplicate, stale, active-but-unhealthy, canceled deployment, wrong commit, changed service or missing proof stops the observer rather than skipping to a favorable result.
4. After verification, independently inspect readiness and record scope. The observer's `source_revision_restored` can be true even if Firestore readiness is 503. `ready_all_three_phases` requires live-watch evidence of readiness in all three phases. Application authenticated acceptance and database restore remain separate `not_run` fields. If a deployment cannot be restored, record failure, do not leave production exposed, and stop the rehearsal. Suspend QA outside approved validation.

A completed prior exercise may be checked retrospectively **while the restored revision is still live** using the same script with `--mode retrospective`. This covers provider history and current restored HTTP only; it deliberately does not reconstruct or assert missing historical HTTP probes, all-phase readiness, or authenticated results. The observer requires the newest three deployments to be exactly the rehearsed sequence; a fourth deployment invalidates that retrospective proof.

## Actual 19 December 2026 rehearsal (observations, not CI attestations)

The first two provider deployments were observed live on the approved free QA service, with manual automatic-deploy configuration. Direct HTTPS checks from the engineering environment established these revision-specific observations:

| Phase | Render deploy ID | Immutable Git revision | `/health` | `/health/identity` | `/health/ready` |
| --- | --- | --- | --- | --- | --- |
| Baseline at 13:41:05 UTC | `dep-dcj6uq6c6qcc73agu2ag` | `c4fbfa7366648e1ffc7bc9157de23b24ca91ba0c` | 200 | 200, exact staging revision | 503 Firestore unavailable |
| Candidate at 13:42:52 UTC | `dep-dcj8iv6k1f9s73aekjv0` | `18528a6b1053bd79cac0bf8376551c3766bcb489` | 200 | 200, exact staging revision | 503 Firestore unavailable |
| Source-redeployment restore at 13:45:07 UTC | `dep-dcj8jqrtqb8s73bln0jg` | `c4fbfa7366648e1ffc7bc9157de23b24ca91ba0c` | 200 | 200, exact staging revision | 503 Firestore unavailable |

All three `/v1/config` observations returned 200, Firestore backend, an empty Firebase project ID, learner services disabled, and AI disabled. This is deliberately credential-free staging; therefore these observations confirm deployability and revision identity, not an authenticated/device or database-backed application acceptance. The short read-only candidate smoke measured 39 GET requests using two workers in ten seconds, 39 HTTP 200, 0 errors, p50 82.72 ms, p95 346.41 ms, and p99/max 7,167.13 ms. The 7.17-second tail latency outlier remains significant: even though p95 was below the smoke threshold, this is not a release performance pass, representative authenticated load, or an approved production performance budget.

The final provider deploy was independently verified `live` and reported `trigger: api`, started 13:43:08.030338 UTC and finished 13:44:03.660350 UTC (approximately 55.63 seconds from start to finish). Direct HTTPS re-confirmed the restored baseline revision. Therefore a real **manual/API source redeployment rollback of the credential-free QA API** is observed, not a Render-native artifact rollback. Firebase readiness remained 503 throughout, database restore and authenticated acceptance were not run, and no production deployment or merge occurred. Local sanitized observations from manual work are not a protected GitHub Actions evidence producer. A report from the observer is likewise operational evidence, not release authorization. The existing release collector and OPA policy intentionally keep the rollback gate blocked until a protected exact-revision workflow producer performs and verifies a fully ready staging rehearsal; separate independent review and actual deployment-path enforcement still apply.

## Regression verification

```bash
python3 -m unittest discover -s audits/engineering -p test_staging_rollback.py
```

The unit suite exercises provider/HTTP contract success and denial cases, including API origin authorization separation, GET-only behavior and redirect refusal. Fixtures use synthetic provider responses. They do not contact Render or execute an actual rollback.
