# Current mobile authentication release checklist
Status: draft; release blocked. Source baseline 28de67921887069d00328011878e8724ca8069df.
App.tsx invokes native Firebase Google and phone sign-in and obtains ID tokens. Legacy session code remains. This is source evidence only, not proof of deployed configuration or successful sign-in.
- [ ] Review identity architecture, onboarding, linking and recovery; reconcile legacy paths.
- [ ] Verify isolated Firebase Android package, signing fingerprints, Google provider and phone test configuration.
- [ ] Verify staging backend Firebase flag, project and server-only credentials; database migration and stable identity mapping.
- [ ] Test genuine Google/phone login, invalid/expired/replayed OTP, cancellation, rate limits and abuse controls.
- [ ] Test refresh, restart, logout, account switch, revocation, network failure and secure local state.
- [ ] Verify legacy history, two-account isolation, response semantics and database effects.
- [ ] Run authenticated Android E2E without skips and physical-device checks; retain redacted evidence.
- [ ] Verify release signing, upgrade, rollback and production approval.
Never use real learner accounts, production OTP bypasses or commit credentials. Do not retire legacy auth until migration evidence and approval exist.

## Production signer registration preflight

Before a production APK dispatch, register the durable release certificate SHA-1 and SHA-256 in the production Firebase Android app `ai.tayar.adaptive`, enable Google sign-in, download its refreshed `google-services.json` and update the existing protected `GOOGLE_SERVICES_JSON_B64` secret through the owner-authorized GitHub environment. Never put that configuration in source control. The production signing workflow compares the actual signed APK SHA-1 with the Android OAuth registration in the configuration and validates the production project, package and Google web client. A mismatch fails before artifact publication. This checks the supplied registration, not the live Google provider or an actual device login; those still require separate acceptance.
