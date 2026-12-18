# Native audit evidence

The hosted Android emulator audit exercises the installable release-configuration QA APK. Maestro smoke and invalid-number validation, Appium accessible login actions, an Android Accessibility Test Framework instrumentation test, Perfetto trace analysis, and screenshot capture are independent checks; any failed check fails the job. A passing smoke flow never implies authenticated navigation or production release acceptance.

- ATF: `prepare-atf.sh` adds the Espresso/ATF test to the CI-generated Android project. The actual instrumentation checks the unauthenticated login root without suppressions and writes `qa-artifacts/native/atf-summary.json` only after the expected AndroidJUnitRunner test executes and passes. This is one screen, not whole-app accessibility certification.
- Perfetto: the synthetic clean launch trace is analyzed with the real Trace Processor. `perfetto-summary.json` reports measured app/main-thread CPU duration and available FrameTimeline samples, plus trace-loss counters. A missing/short trace or missing app CPU evidence fails analysis; missing frame samples are explicitly unavailable. No performance budget is approved yet.
- Pixelmatch: `login.png` is a candidate screenshot only. Emulator status-bar normalization reduces visual noise; an independently approved image of the same screen is still required. No automatic baseline approval.
- `check-results.tsv` records the exit code for each independent check. Missing/failed checks are not passes.
- Authenticated navigation runs only with an explicitly requested, verified non-production Firebase/backend configuration and dedicated credentials. Raw authenticated Maestro files remain in a temporary directory and are removed; the uploaded JUnit preserves only test counts and outcome types. Any final screenshot is captured after a verified app-data reset.

MobSF also requires the trusted scanner and QA APK. None of the new native device checks counts as verified until its job actually executes successfully. Storybook, GlitchTip, ReportPortal, OpenProject, Backstage and Woodpecker are not counted as operational until their actual services or tests execute.
