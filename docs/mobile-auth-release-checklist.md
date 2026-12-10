# Tayar.ai mobile authentication release checklist

The mobile app intentionally supports **SMS OTP and Google OAuth only**. Email/password endpoints are disabled.

## Supabase Auth configuration

- Enable Phone authentication and configure a real SMS provider with delivery, spending limits, per-phone/IP rate limits, and abuse alerts.
- Enable Supabase CAPTCHA protection for phone OTP before public launch; the client-side resend cooldown is only a UX guard and is not an abuse-control boundary.
- Enable the Google provider and configure the Google OAuth client ID/secret in Supabase Auth. Keep provider secrets in Supabase; never ship them in the app or backend public config.
- Add this exact callback to Supabase Auth > URL Configuration > Additional Redirect URLs:
  - `tayarai://auth/callback`
- Ensure the Google OAuth consent screen and authorized redirect URI include the Supabase project's OAuth callback URL shown by Supabase, not the app's custom scheme. Supabase completes the Google flow and then redirects to the app.
- Verify the app's custom scheme is `tayarai` in `mobile/app.json`.
- Keep the Supabase service-role key server-side only. `/v1/config` may return only the project URL and public anon/publishable key.

## Live provider configuration gap found on 2026-12-10

The production Supabase project currently used by the mobile app is `nuekfvbcvcvzpriqphzr`. Its Auth logs show:
- Google OAuth: `provider is not enabled`.
- Phone OTP: `phone_provider_disabled` / `Unsupported phone provider`.

These are project configuration errors, not invalid learner credentials.

### Configure Google OAuth

1. Open [Supabase Authentication → Sign In / Providers](https://supabase.com/dashboard/project/nuekfvbcvcvzpriqphzr/auth/providers) and enable **Google**.
2. Create/configure the Google OAuth client in [Google Auth Platform → Clients](https://console.cloud.google.com/auth/clients). Keep the client secret in Supabase only.
3. Add this Supabase callback URL to the Google OAuth client's **Authorized redirect URIs**:
   - `https://nuekfvbcvcvzpriqphzr.supabase.co/auth/v1/callback`
4. Add the app callback to [Supabase Authentication → URL Configuration](https://supabase.com/dashboard/project/nuekfvbcvcvzpriqphzr/auth/url-configuration) → Additional Redirect URLs:
   - `tayarai://auth/callback`
5. The Android application ID is `ai.tayar.adaptive`; the Expo deep-link scheme is `tayarai`. If creating an Android OAuth client, register the package and the SHA-1 fingerprint for the APK signing certificate as required by Google's Android setup.

### Configure phone OTP

1. In the same Supabase **Sign In / Providers** page, enable **Phone**.
2. Configure an SMS provider (for example, Twilio) with its Account SID, Auth Token and Messaging Service SID, then save. Supabase cannot send real OTP messages until an SMS provider is configured.
3. Set sensible OTP expiry, per-phone send frequency, global rate limits and abuse monitoring. Enable CAPTCHA before public launch.
4. Test with a real phone number in E.164 format (for India, `+91XXXXXXXXXX`). Expect SMS provider charges.

### Important: production vs test credentials

The Appetize APK currently defaults to the live Render API, and the live API points to the production Supabase project above. Do **not** add fixed test phone numbers/OTPs or use a personal OTP as a GitHub Actions secret against production. Before automated authenticated tests, create a separate non-production Supabase project and staging API environment, then use a dedicated test user and fixed OTP there. Do not test persistent answer submission with a production learner account.

## Release verification

- Send and verify an SMS OTP on a real phone; confirm wrong, expired, replayed, and rate-limited codes fail.
- Complete Google sign-in on a physical Android device, including cancellation and denied-consent cases.
- Confirm tokens persist securely, refresh rotates the session, logout requests provider-side session revocation when reachable (and always clears local tokens), and protected API routes reject missing/invalid tokens.
- Confirm backend health/readiness, source-verification gates, answer idempotency, and AI hint cache behavior.
- Run GitHub Actions: Quality Gates, Backend CI, Dependency Audit, Monitoring Config CI, and Android APK.
- A workflow-generated APK signed with a one-time QA key is installable for testing but **cannot be used for reliable production upgrades**. Configure the persistent Android signing secrets before publishing a production release.

## Database hardening applied

- Attempts are graded using the server-side answer key and inserted using the backend service role only. Direct `INSERT` privileges and the client insert RLS policy are revoked; users can still read only their own attempts.
- Idempotency keys are bound to the question, answer, elapsed time, and confidence to reject mismatched retries.
- The per-key AI hint lock registry is bounded to avoid retaining an unbounded map of unique keys.

The project function `public.rls_auto_enable()` is an event-trigger function. Execute permission was revoked from `PUBLIC`, `anon`, and `authenticated`; verification confirmed the event trigger remains attached and those roles can no longer execute the function directly.
