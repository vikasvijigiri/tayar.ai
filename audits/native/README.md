# Native audit evidence

The hosted Android emulator audit exercises the installable release-configuration QA APK. Maestro smoke and invalid-number validation, Appium accessible login actions, an Android Accessibility Test Framework instrumentation test, Perfetto trace analysis, and screenshot capture are independent checks; any failed check fails the job. A passing smoke flow never implies authenticated navigation or production release acceptance.

- ATF: `prepare-atf.sh` adds the Espresso/ATF test to the CI-generated Android project. The actual instrumentation checks the unauthenticated login root without suppressions and writes `qa-artifacts/native/atf-summary.json` only after the expected AndroidJUnitRunner test executes and passes. This is one screen, not whole-app accessibility certification.
- Perfetto: the synthetic clean launch trace is analyzed with the real Trace Processor. `perfetto-summary.json` reports measured app/main-thread CPU duration and available FrameTimeline samples, plus trace-loss counters. A missing/short trace, missing app CPU evidence or nonzero data-loss counters fail analysis. Frame duration and jank classification availability are reported separately. The reason histogram counts overlapping flags on each frame (not mutually exclusive app causes); unclassified samples are excluded from the classified jank fraction. No performance budget is approved yet.
- Pixelmatch: `login.png` is a candidate screenshot only. Emulator status-bar normalization reduces visual noise; an independently approved image of the same screen is still required. No automatic baseline approval.
- `check-results.tsv` records the exit code for each independent check. Missing/failed checks are not passes.
- Authenticated navigation runs only with an explicitly requested, verified non-production Firebase/backend configuration and dedicated credentials. Raw authenticated Maestro files remain in a temporary directory and are removed; the uploaded JUnit preserves only test counts and outcome types. Any final screenshot is captured after a verified app-data reset.

MobSF also requires the trusted scanner and QA APK. None of the new native device checks counts as verified until its job actually executes successfully. Storybook, GlitchTip, ReportPortal, OpenProject, Backstage and Woodpecker are not counted as operational until their actual services or tests execute.


## Synthetic Perfetto baseline and next measurement

[Mobile E2E run 50384555446](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50384555446)
recorded 22 complete app surface samples in a roughly 10.23-second clean login
launch/gesture trace: mean 129.982 ms, maximum 426.948 ms, all 22 flagged.
Offline inspection of the raw FrameTimeline events reproduced those durations
and found 15 app deadline misses, 8 SurfaceFlinger CPU deadline misses,
16 buffer-stuffing flags, and 9 prediction-error flags; causes overlap.
These are emulator diagnostics, not an assertion that each frame is slow
because of application code. The app previously requested the unused learner
catalogue and health/config during login; those reads now wait for sign-in.
Compare the same synthetic scenario after the change and retain raw evidence.
Physical-device cold-start and interaction measurements plus approved budgets
are still required for a production performance acceptance decision.

## CI Maven Central availability

Android CI uses `ci-central-mirror.gradle` to redirect only the two existing HTTPS Maven Central origins to the [Google Cloud hosted Central mirror](https://docs.cloud.google.com/docs/buildpacks/java#google_cloud_hosted_maven_central_mirror). Other repositories, dependency versions, test instrumentation, and signing are unchanged. Both APK and E2E jobs execute an offline Gradle configuration probe before building, use bounded HTTP 429 retries, and include the routing configuration in the cache key. A build or probe failure remains a failure; it is not device acceptance.
