# APK static security scan

Mobile E2E runs an isolated local MobSF container after it uploads the build's
actual signed APK, even if a later emulator test fails. The scanner container
uses an immutable image digest, is bound to loopback, and receives an ephemeral
masked API key. No production signing key or production account credentials
are used. This is static APK analysis, not dynamic security certification.

## Measured baseline

[Mobile E2E run 50384555446](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50384555446),
[MobSF job 155451585476](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50384555446/job/155451585476),
2026-12-18 UTC, reported score **52/100**, zero high-risk AppSec findings,
zero high-risk manifest findings, and zero detected trackers (432 entries in
the scanner's catalog). The scanned QA APK SHA-256 was
`5b93b24b0897cfdd846f64d284a54f9a3b2404ef65cf76b8693e667f3697b247`.
The preceding measured score documented in [security-evidence.md](security-evidence.md)
was 43/100. The prior sanitizer did not retain warning and hotspot categories,
so no individual medium-risk warning can be attributed to the 52/100 scan.

## Gate and evidence

The scanner-reported package and SHA-256 must match the uploaded app
before a summary is produced; the summary independently checks that the
private evidence matches the APK being hashed. Missing or malformed severity
lists fail closed. The high-risk gate still rejects every high-risk finding,
including unknown scanner rules and discrepancies in the AppSec versus
manifest sections.

Warning and hotspot counts, fixed section and diagnostic labels, and counts
of unrecognized findings are now available to prioritize remediation in the
next native build. Unknown labels collapse to counts or `other`, not arbitrary
source text. Raw reports, class names, domain names, source paths, possible
secrets, and detailed descriptions remain private and ephemeral. AppSec and
manifest counts are separate views and must not be added together. Title
code counts can overlap if one finding matches multiple fixed patterns.

A passing high-risk gate is not a clean scan: `review_required` is true when
warnings, hotspots or high-risk findings remain. The severity fields and
manifest rule identifiers follow the scanner's versioned
[AppSec dashboard source](https://github.com/MobSF/Mobile-Security-Framework-MobSF/blob/v4.7.1/mobsf/StaticAnalyzer/views/common/appsec.py)
and [Android manifest rules](https://github.com/MobSF/Mobile-Security-Framework-MobSF/blob/v4.7.1/mobsf/StaticAnalyzer/views/android/kb/android_manifest_desc.py).
The native workflow must still run to measure the new build and review its
findings before claiming an improved security score.


## Permission minimization follow-up

[Mobile E2E run 50477477268](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50477477268) built and scanned the signed QA APK with SHA-256 `08ab1ac515f727dd4c2d47004e595757ded9a7ae8d548709a85650ed5db5caa9`. MobSF reported 52/100, 0 high-risk findings, 17 warnings, 1 hotspot and 0 detected trackers. Native acceptance failed separately; the scan must not be interpreted as acceptance. Inspection of the exact APK manifest confirmed unnecessary `SYSTEM_ALERT_WINDOW`, `READ_EXTERNAL_STORAGE` and `WRITE_EXTERNAL_STORAGE` declarations. The learning app does not need an overlay or shared storage access. The Expo config blocks those permissions and explicitly disallows cleartext traffic; the existing backup restriction remains. Required launcher and Firebase authentication callbacks are intentionally not disabled merely to improve scanner numbers. Exported services/receivers and remaining code/manifest warnings still require review.

Both Android build workflows now inspect the final merged, signed APK manifest with the SDK's `apkanalyzer` and fail closed before upload if forbidden permissions return, Internet is missing, the application is debuggable, backup or cleartext is enabled, or an unreviewed network security configuration overrides the policy. The validator's fixtures cover missing and unsafe settings; Expo introspection checks source plugin application but is not a substitute for inspecting the actual APK. A fresh real MobSF result is required to claim any score improvement.
