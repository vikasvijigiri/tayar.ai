# Boundary hardening and release pipeline reliability

Baseline b1803026: nine Engineering Audit jobs passed, selected candidate Scorecard 9.3/10 (pinning 6); repository-wide 3.2/10. These are prior evidence, not results for this change.

- Prevent deeply nested or malformed unverified JWT routing payloads from throwing unexpected parser exceptions. Routing hints remain unauthenticated; provider verification is unchanged.
- Reject nonfinite retry budgets; ignore nonfinite Retry-After values.
- Sanitize malformed upstream RPC error-code types rather than throwing an unhandled TypeError. Preserve documented error mappings and owner scoping.
- Add deterministic seeded binary-token and header fuzz regressions plus parameterized malformed error and retry tests. This is local regression fuzzing, not a claim of OSS-Fuzz participation.
- Previous Android E2E failed on NDK 27.1.12297006 installation, invalid ZIP (job on 12ebe2f). Verify the actual SDK installation before Gradle and retry bounded SDK installation. Do not retry arbitrary Gradle failures. The preflight must be revisited if Expo/React Native changes its required NDK.
- Pin the additional security-workflow Gitleaks image to the previously verified image digest; reuse the reviewed backend dev manifest for Firebase emulator tooling.

All checks need rerunning. No changes to repository administration, required checks, production deployment, signing secrets or payment behavior.
