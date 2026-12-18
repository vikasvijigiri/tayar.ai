# Native login screenshot reference (pending review)

`login.png` and `login.json` are intentionally absent until an independent reviewer approves a genuine screenshot. Do not create a reference automatically from the current candidate. Review the **unauthenticated** `native/login.png` from the successful Mobile E2E `tayar-android-emulator-qa` artifact; inspect it at the original resolution, confirm it contains no credentials or personal data, and record the originating run and commit. The screenshot must use the same Android API 35 AOSP x86_64 Pixel 2 emulator profile and capture procedure as the candidate.

A maintainer may propose the PNG and the following metadata structure in a dedicated review PR. Replace all placeholders with verified values from the run and independent visual review:

```json
{
  "schema_version": 1,
  "screen": "login",
  "device_profile": "android-api35-aosp-x86_64-pixel_2",
  "reference_commit": "<40-character build commit>",
  "reference_run_id": "<GitHub Actions run ID>",
  "sha256": "<sha256sum of the reviewed login.png>",
  "width": 0,
  "height": 0,
  "approval_review_url": "<GitHub pull request review URL with #pullrequestreview-ID>"
}
```

Protect the baseline and metadata as a pair with required independent review. Propose the PNG and substantive metadata first (the review URL may be a placeholder on the reviewed commit). After a different trusted repository contributor approves that exact revision, record their review URL; the PR must then be merged. The checker uses the read-only GitHub token to verify that the PR is merged in the same repository, the review is approved by a trusted contributor other than the PR author, and the reviewed commit has the exact PNG digest and all substantive metadata fields. This avoids circular review-ID requirements and prevents an unrelated or invented review URL from passing. Protect production promotion and workflow files separately; the checker cannot enforce repository branch-protection settings.

Candidate provenance and visual results are written to `qa-artifacts/`; the result is `pending` when both reference files are absent, `failed` on malformed evidence or any Pixelmatch-detected changed pixel, and `passed` only after a comparison with a validated reference and an independently verified review. Missing GitHub credentials when a reference exists leave a matching comparison pending. The pixel threshold is fixed at 0.1 with anti-aliased pixels included and zero reported changed pixels allowed. PNG encoding differences without visually changed pixels are permitted. A changed image or changed device profile requires a new independent review. Do not loosen the pixel policy to make candidate failures disappear.

Run after capturing the screenshot and generating candidate provenance. In Actions, grant `contents: read` and `pull-requests: read` and provide `GITHUB_REPOSITORY` and `GITHUB_TOKEN` (read-only token, never log it):

```bash
npm install --prefix audits/engineering --no-save --package-lock=false pixelmatch@7.1.0 pngjs@7.0.0
node audits/engineering/visual-acceptance.mjs qa-artifacts/native/login.png qa-artifacts/native --require-approved
```

This explicit command fails closed for pending or failed acceptance. Routine candidate audits may omit `--require-approved` so screenshot collection does not require a preexisting baseline; the evidence still records `pending`, never `passed`.

## All-screen acceptance

The approved design mockups are the visual target; native baselines are separately reviewed, deterministic device screenshots. The authenticated screen allowlist is today, learn, course-details, practice, answer-result, progress, revision, pro-checkout, and profile. The same review metadata/digest policy applies to each named PNG/JSON pair. Dedicated QA captures stay in private runner storage and only per-screen numerical comparison/status evidence is uploaded. To require all ten screens, dispatch Mobile E2E with both require_authenticated and require_visual enabled. Missing evidence cannot be marked passed. The authenticated journey uses a real staging answer submission, never production credentials. Human visual review remains necessary before approving native baselines.
