# Release evidence evaluation

## Scope and trust boundary

The OPA repository policy is fail-closed. This is a release acceptance
decision, not a deployment workflow or a certification of production. An
offline JSON file is not trustworthy by itself: do not use a hand-written
evidence file to authorize deployment. The collector is the production
intended input producer for automated gates; it reads GitHub Actions metadata
directly and does not accept user-supplied `passed` flags.

In a manual validation workflow, use an exact, trusted checked-out commit,
`contents: read` and `actions: read`, the workflow's own GitHub repository,
branch and SHA, and only a read-only GitHub token:

```bash
python3 audits/engineering/collect-release-evidence.py \
  --engineering-run "$ENGINEERING_RUN" \
  --security-run "$SECURITY_RUN" \
  --opengrep-run "$OPENGREP_RUN" \
  --mobile-run "$MOBILE_RUN" \
  --output release-evidence.json
bash audits/engineering/evaluate-release.sh release-evidence.json
```

The collector requires `GITHUB_TOKEN`, `GITHUB_REPOSITORY`, `GITHUB_SHA` and
`GITHUB_REF_NAME` from the workflow context. The four numeric arguments are
existing run IDs, not trust decisions. It checks the expected workflow path,
repository of the run and candidate, branch, SHA, trigger event, latest
attempt, complete job list, job revision, job outcome and exact required
successful step names. Skipped checks, foreign or stale runs, missing and
conflicting metadata, partial job lists and failed workflow conclusions cannot
authorize a release. A partial rerun without all required jobs in the latest
attempt is deliberately rejected; run the whole workflow if necessary.

The Engineering Audit run must be manually dispatched with
`require_release_coverage=true`. The ordinary regression audit enforces the 90% application line coverage floor; release acceptance additionally
requires a separate successful 90% gate on the same coverage.py XML produced
by the full application test suite. The gate uses exact covered/executable line
counts, not rounded display percentages. A push run, missing result, or
skipped release threshold cannot authorize a release.

The Mobile E2E manual workflow has an explicit require_authenticated input.
Use it only with dedicated non-production Firebase credentials and a test
backend. Configure these narrowly scoped Actions credentials and variable before
requesting authenticated acceptance (never production credentials):

- `QA_GOOGLE_SERVICES_JSON_B64`: base64-encoded dedicated QA Firebase Android
  client config.
- `QA_API_BASE_URL` (Actions variable): verified non-production API base URL.
- `QA_TEST_PHONE`, `QA_TEST_OTP`: dedicated synthetic test account only.
- `QA_ANDROID_KEYSTORE_BASE64`, `QA_ANDROID_KEYSTORE_PASSWORD`,
  `QA_ANDROID_KEY_ALIAS`, `QA_ANDROID_KEY_PASSWORD`: dedicated QA signing
  identity registered with the QA Firebase project; never the production key.
  All four must be configured together.

The mobile run must also pass the final signed APK least-privilege manifest gate.
Missing credentials, skipped authenticated navigation, invalid JUnit
or missing candidate provenance must fail. Automatic branch audits intentionally
exclude authentication secrets and are not valid authenticated release
acceptance evidence. The visual release step must enforce an independently
reviewed real baseline, not the synthetic Pixelmatch comparator smoke test.

All automated release gates have scope limits. For example, successful CodeQL
execution alone does not establish that every security finding is resolved.
Review the actual findings before release.

## Outstanding deployment prerequisite

The release policy requires `main` and all six concrete release gates.
The collector deliberately reports rollback as `not_run` because no trusted
staging rollback rehearsal producer exists yet. A successful staging rollback
exercise, with verified candidate and previous known-good revisions and
restored health, must be implemented and verified before this gate can pass.
Do not add placeholder rollback results or caller-provided approval flags.

Before any production deployment is wired to this gate, establish owner-approved
protected branch and deployment environment rules, independent approval of
reviewed visual baselines, rollback evidence production and protected review,
and authoritative verification that the promoted APK/service revision matches
the tested candidate. The staged mobile test APK is not interchangeable with
a production-signed artifact. Resolve production artifact identity and signing
before distribution. The Render service and Android publication flows are not
automatically protected by this offline gate; do not claim enforcement until
the actual deployment paths consume trustworthy evidence and fail closed.

No production service, deploy hook or signing configuration is changed by this
policy. The synthetic unit tests demonstrate allow/deny logic only and are
never release evidence.
