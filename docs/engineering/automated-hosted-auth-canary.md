# Automated hosted Firebase canary

This is a noninteractive operator-authorized check using the existing Firebase
Admin identity in the Render production runtime. It uses the Android Firebase
client API key (already embedded in the distributed APK), not an admin key.
Never change Firebase API restrictions just to make this check pass.

- Default off. Enable on the exact production Render service only by setting
  HOSTED_AUTH_CANARY_ENABLED=true and HOSTED_AUTH_CANARY_CLIENT_KEY to the
  existing Firebase client configuration key. No new public route is added.
- Runs after startup, with a delay for routing. Exact main repo/branch, service
  ID, commit format, Firebase project and Firestore backend are required.
  Emulator and staging configurations are refused.
- One reserved UID and distinct display label; creation is idempotent. Existing
  identities with a different label, email, phone, provider links or custom
  claims are rejected, not changed. Never use a human learner account.
- Firebase Admin issues a short-lived custom token internally. The documented
  Identity Toolkit REST API exchanges it for a Firebase ID and refresh token.
  The existing protected hosted smoke verifies the ID token against the public
  production API, including anonymous/invalid rejection and empty synthetic
  learner history. The Secure Token API refreshes the credential and the
  hosted smoke repeats, verifying the same identity. No token is logged,
  returned, committed or stored; provider errors are sanitized. No purchase,
  answer submission, real learner read or deletion is initiated.
- Check Render deploy metadata and the log
  HOSTED_AUTH_CANARY_PASSED revision=<expected main SHA> only after the intended
  deployment is live. Any missing or failed result is **not accepted**. A
  canary failure does not bring down the public learning API.
- Disable the canary setting when the verification session is over, or leave
  enabled for one bounded check per production process start if desired.
- The scope is real hosted custom-token and refresh acceptance, not Google
  OAuth/phone OTP login. The physical client provider flow and signed release
  still have separate acceptance evidence.

References:
- https://firebase.google.com/docs/auth/admin/create-custom-tokens
- https://firebase.google.com/docs/reference/rest/auth/
- https://firebase.google.com/docs/projects/api-keys
