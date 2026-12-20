# Android static security and QA signing

## Verified baseline — 2026-12-18

Mobile E2E run [50222765220](https://github.com/vikasvijigiri/tayar.ai/actions/runs/50222765220)
at commit `152f6c303aa41afc8cff6df4fc0fd0573cbfe674` passed its Android emulator
job but failed its MobSF job. Its security score was 43 and its high-risk
sections were certificate and manifest. The safe diagnostic identified a
debug certificate. The build log independently confirmed minSdk 24 and
targetSdk 36. MobSF's upstream manifest rule
[vulnerable_os_version](https://github.com/MobSF/Mobile-Security-Framework-MobSF/blob/v4.6.9/mobsf/StaticAnalyzer/views/android/kb/android_manifest_desc.py)
flags minSdk below API 26 as high risk and recommends API 29+ to avoid
the older Android platform warning. This makes minSdk 24 a concrete
configuration defect and likely source of the manifest finding. The exact
old manifest rule identifier was not captured by the previous sanitizer.

## Remediation and compatibility

Expo's documented
[`expo-build-properties.android.minSdkVersion`](https://docs.expo.dev/versions/latest/sdk/build-properties/)
is set to 29. This means the app now requires **Android 10 or later**,
dropping support for Android 7–9 (API 24–28) in exchange for a supported
platform floor; this is an explicit product compatibility tradeoff and
does not guarantee that users' installed operating systems are patched.
Existing `allowBackup: false` remains in place.

The emulator smoke APK is signed with a unique short-lived, non-debug QA
certificate. The same certificate is used for its instrumentation test
APK. APK signatures use modern v2/v3 schemes without v1; both APKs are
verified and their SHA-256 signer fingerprints must match. Only hashes
and signing mode are published. The temporary private key is deleted on
every shell exit. These APKs are for QA, not distribution or production
updates; the Android APK release-signing workflow is unchanged.

Authenticated acceptance requires a separately approved staging Firebase
configuration and a dedicated staging QA keystore whose certificate
fingerprint has been registered with that non-production Firebase project.
The signing script refuses partial credentials and refuses persistent QA
credentials for ordinary smoke builds. The dedicated key must never be
the production distribution key. Do not provision secrets in source code.

The scanner's private report remains temporary; public evidence contains
only APK checksum, pinned scanner image, severity counts and fixed
diagnostic identifiers. Any high finding, including one unknown to the
sanitizer, still fails the gate. The scanner's tracker catalog size is not
a count of trackers detected in the app; those metrics are emitted
separately. A passing synthetic sanitizer test does not establish a
passing APK scan.

## Verification

Run `python3 -m unittest discover -s audits/native -p 'test_mobsf_summary.py'`
and separately `python3 -m unittest discover -s audits/native -p 'test_sign_qa_apk.py'`.
These tests exercise redaction, high-risk rejection, report shape checks,
credential gating and signing fingerprint comparison against test doubles;
actual APK signing, manifest generation, instrumentation, and MobSF must
be verified by the hosted Android workflow for the new commit. Until it
passes, the new APK must not be treated as security-approved.
