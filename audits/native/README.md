# Native audit evidence

Appium verifies the real Android login view. Perfetto captures a five-second synthetic system trace, not a performance certification. The login screenshot is a candidate baseline only: visual acceptance requires an independently approved reference image. No automatic baseline approval. Native accessibility checks require an instrumented Android test APK using Android Accessibility Test Framework. MobSF requires a trusted scanner and the release APK. Storybook, GlitchTip, ReportPortal, OpenProject, Backstage and Woodpecker are not counted as operational until their actual services or tests execute.

The audit push workflow runs without phone/OTP secrets; authenticated acceptance remains separate.
