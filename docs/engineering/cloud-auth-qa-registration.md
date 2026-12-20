# Authenticated cloud QA registration

Manual authenticated Mobile E2E requires an isolated QA Firebase registration.
The native client JSON remains in `QA_GOOGLE_SERVICES_JSON_B64` and is restored
to a new owner-only runner file; production Firebase configuration is used only
to verify distinct identities and is never restored for authenticated QA.

Configure the following **public repository variables** independently of secrets:
- `QA_API_BASE_URL` — approved non-production HTTPS origin
- `QA_PUBLIC_FIREBASE_PROJECT_ID` — exact QA Firebase project ID
- `QA_PUBLIC_FIREBASE_PROJECT_NUMBER` — exact QA Firebase project number
- `QA_PUBLIC_GOOGLE_WEB_CLIENT_ID` — exact QA OAuth web client registration

The latter three public values must match the QA native registration; the
workflow refuses a missing or mismatched value rather than exporting
arbitrary values derived from secret configuration. The native project identity
and credential boundary still apply. These public identifiers are not passwords,
private keys or access tokens.

The separate Android Device Emulator QA workflow uses a disposable demo project
and exact loopback endpoint. It does not require these cloud QA variables or
constitute cloud provider, production device, SMS or distribution acceptance.
