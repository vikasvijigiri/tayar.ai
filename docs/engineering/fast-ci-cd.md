# Fast development CI/CD lane

The repository now separates developer feedback from release certification.

## Fast feedback

`Fast feedback` runs mobile source/type/contract checks and backend lint plus
Firestore contract tests in parallel. It uses the npm and pip caches and cancels
superseded runs. It does not start Gradle or an Android emulator.

## Release confidence

Android APK signing, hosted Maestro E2E, Firebase emulator acceptance, and
deployed smoke remain on mobile changes, main-branch delivery, manual dispatch,
or release workflows. These checks validate different failure classes and are
not replaced by source checks.

## Interactive mobile development

Pull requests do not build an APK or boot an emulator by default. The Fast
feedback workflow validates mobile source/type/contracts instead. Add the
`full-mobile-build` label when an installable APK is needed, and
`full-mobile-e2e` when hosted Maestro validation is needed. Both workflows also
remain available through **Actions → Run workflow** and run automatically for
main/release delivery.

No hosted CI system can guarantee every full build in under one minute: runner
startup, dependency cache misses, Gradle compilation, emulator boot, and cloud
deployment are variable. The practical target is sub-minute local/source
feedback, a few-minute PR fast lane, and asynchronous release gates.
