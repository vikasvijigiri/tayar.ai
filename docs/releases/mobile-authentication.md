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
