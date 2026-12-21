# Production synthetic Firebase authentication smoke

Scope: positive hosted API bearer validation, not a real learner login or physical-device acceptance. Use only an owner-created, dedicated, empty test account in the existing production Firebase project `tayar-ai-9`. The backend can initialize its synthetic learner profile while resolving an authenticated GET. No answer submissions, purchases, AI calls, data deletions, or real-user reads are permitted.

Before dispatch:
- Independently verify the production service is running the intended main revision using Render deploy metadata.
- Create the `production-auth-smoke` GitHub environment with main-only deployment branch policy, independent review where available, and no other users' credentials.
- Set `PROD_AUTH_TEST_UID` to the dedicated synthetic account UID (environment variable).
- Set `PROD_AUTH_TEST_ID_TOKEN` as an environment secret from a fresh, short-lived native Firebase ID token for that synthetic account. Do not use a refresh token, password, service-account key or any real learner's token. Do not paste it into chat, Git, logs, an issue, or a workflow input.
- Dispatch only from main with `I_CONFIRM_SYNTHETIC_PROD_ACCOUNT`. Delete the temporary environment secret after the run.

The script preflights the token's untrusted claims against the exact expected account, issuer, audience and expiry, then requests a fixed HTTPS origin with redirects disabled. The server verifies the actual signed bearer. The smoke checks empty synthetic history and summary and rejection of anonymous/invalid credentials. Raw claims, response bodies and bearer values are never printed. If the test account has any attempts, the test fails. Independently verify Render revision again after the run.

This test cannot establish Google/phone client login, restart persistence on a real production device, full release acceptance or payment-provider acceptance. Those require separate evidence.
