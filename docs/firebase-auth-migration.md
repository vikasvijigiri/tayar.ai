# Firebase Authentication migration (staged rollout)

> **Status clarification (2026-12-14):** Historical staged plan. Native Firebase Google/phone code now exists and is invoked by App.tsx; production configuration, identity provisioning, refresh/recovery and cutover remain unverified. See [current release checklist](releases/mobile-authentication.md).


## Chosen architecture

- Firebase Authentication owns sign-in, identity, Google provider and phone OTP.
- The FastAPI service verifies Firebase ID tokens with the Firebase Admin SDK.
- Supabase PostgreSQL remains the source of truth for the verified question bank, answer keys, attempts and adaptive history.
- public.app_users.id is the stable learner ID used by application data. It is independent of Firebase UIDs and Supabase Auth UUIDs.
- public.user_identities is a server-only provider-subject mapping. Never expose it through the client or accept a client-supplied app_user_id.

## What this first PR does

1. Adds Firebase Admin SDK token verification as an isolated backend module.
2. Adds a database migration that creates stable application-user and identity tables.
3. Backfills one stable app-user row for every existing Supabase Auth user and every distinct learner UUID referenced by attempts.
4. Seeds legacy Supabase identity links and changes the attempts foreign key to reference app_users, preserving all existing user_id values.
5. Keeps existing Supabase sign-in and API bearer-token behavior unchanged. This is a foundation PR, not the production auth cutover.

## Account continuity and linking rules

A Firebase UID must never be matched to an old Supabase account by email address or phone number alone. Those attributes can be changed, reused, unverified or shared.

To retain an existing learner's history, the future linking endpoint must require both:
- a valid Firebase ID token verified by Firebase Admin SDK; and
- a still-valid legacy Supabase access token verified against Supabase Auth.

The backend then links the verified Firebase UID to the exact legacy Supabase UUID already represented by app_users.id. Enforce uniqueness and reject attempts to attach either provider identity to a different app user. Do not delete or rewrite historical attempts.

If the old session is unavailable, use an explicit account-recovery process; do not silently merge accounts. A new Firebase-only learner receives a new app_users.id.

## Rollout phases

### Phase 1 — foundation (this PR)
- Add the stable identity schema and Firebase token verifier.
- Run unit tests and migration checks in CI.
- Do not change mobile sign-in, Render environment, Supabase Auth settings or production data.

### Phase 2 — account linking and dual-token API
- Add a transactional account-linking endpoint that verifies both providers.
- Add Firebase bearer-token support to protected API routes behind a feature flag.
- Resolve every verified Firebase UID to app_users.id server-side.
- Keep the legacy Supabase token path available during migration.
- Add two-user isolation, revoked-token, expiry, replay and account-collision tests.

### Phase 3 — mobile Firebase sign-in
- Configure Firebase Android app ai.tayar.adaptive and its SHA fingerprints.
- Add the pinned React Native Firebase Auth native dependency compatible with the Expo SDK and development build.
- Implement Google and phone OTP sign-in, ID-token refresh, sign-out and secure local state.
- Link existing users before switching their API identity to Firebase.
- Keep the Supabase database client/server integration for data only.

### Phase 4 — controlled production cutover
- Configure FIREBASE_PROJECT_ID and server-only Firebase Admin credentials in Render.
- Test on a staging Firebase/Supabase environment first.
- Enable Firebase API auth for a small cohort, verify attempt history and isolation, then expand.
- Retire Supabase Auth only after account-link coverage and rollback readiness are demonstrated.

## Backend configuration

Required for Firebase token verification:
- FIREBASE_PROJECT_ID: Firebase project ID.
- Either FIREBASE_SERVICE_ACCOUNT_JSON containing the service-account JSON object, stored only as a Render secret, or GOOGLE_APPLICATION_CREDENTIALS pointing to a service-account file supported by Application Default Credentials.

Never commit service-account JSON, private keys, client secrets or production tokens. The mobile app must never receive Firebase Admin credentials or Supabase service-role credentials.

The Admin SDK verifier checks token validity and revocation by default. It does not make authorization decisions from client-editable profile metadata; application roles and ownership must be derived from server-side records.

## Migration safety / rollback

- The SQL migration does not delete auth users or attempts and does not rewrite existing learner UUIDs.
- Do not run this migration in production until staging backup/restore and foreign-key validation pass.
- The migration is additive except for changing the attempts foreign key target from auth.users to app_users; rollback must restore the FK only after confirming all attempts belong to extant auth.users rows.
- Do not disable Supabase Auth during the staged rollout. Existing sessions are required for safe account linking.

## Phase 2: dual-token account linking and backend identity resolution

- `POST /v1/auth/link` requires a Firebase ID token in `Authorization: Bearer` and a still-valid legacy Supabase access token in `X-Legacy-Supabase-Token`.
- The API verifies both tokens independently. It never links by email or phone.
- A service-role-only Postgres function links identities atomically and rejects cross-account collisions. Repeating the same link is idempotent.
- Protected learner endpoints resolve Firebase UIDs to stable `app_users.id` only when `FIREBASE_AUTH_ENABLED=true`; legacy Supabase sessions continue using their preserved UUID.
- Firebase identities without an explicit link are rejected. Firebase Admin configuration errors fail closed.
- The feature flag remains off by default. Apply both migrations to a staging database, configure staging Firebase Admin credentials, and run identity-continuity tests before enabling it.
- Production cutover and mobile Firebase sign-in are out of scope for this PR.
