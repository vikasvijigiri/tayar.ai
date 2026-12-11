# Tayar.ai — Adaptive RRB NTPC preparation

Android-first adaptive exam preparation. RRB NTPC is the first exam configuration; the engine is intended to support additional exams through configuration and verified content.

## Stack
- Expo React Native + TypeScript
- FastAPI backend on Render
- Supabase PostgreSQL/Auth with Row Level Security
- AI gateway adapters: Groq, Gemini, Cerebras
- Prometheus metrics endpoint and provisioned Grafana dashboard
- GitHub Actions tests and Android APK/AAB build artifacts

## Source integrity
A reviewed starter SQL seed is provided at `backend/supabase/seed_verified_math.sql`. It contains 14 questions across Number System, L.C.M and H.C.F, Percentage, Time and Work, and Pipe and Cistern. Each question's wording, original options, answer key and source page/shift were checked directly against the uploaded PDFs. The solution steps are independently authored and arithmetically checked, not claimed as verbatim PDF explanations. Run the seed only after `backend/supabase/schema.sql`; the app will not show these questions until the seed has been applied to the connected Supabase project. Continue importing only questions verified directly against source PDFs. AI must never alter the stored answer key.

## Backend local run
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Endpoints:
- `GET /health` — process health
- `GET /v1/config` — supported exam and adaptive metrics
- `GET /metrics` — Prometheus request count and latency metrics
- `POST /v1/auth/refresh` — server-side Supabase session refresh/rotation. The Android app uses Supabase SMS OTP and Google OAuth with PKCE; access/refresh tokens and the OAuth verifier are stored through Expo SecureStore.
- `GET /v1/questions` — active, source-verified questions only; excludes answer keys
- `POST /v1/questions/{question_id}/answer` — authenticates the user, grades server-side against the stored answer key, and persists the attempt under RLS
- `GET /v1/attempts/summary` — authenticated accuracy, recent accuracy and average response-time metrics
- `GET /v1/attempts/history` — paginated, authenticated recent answer history for review; does not expose answer keys
- `POST /v1/attempts/preview` — development-only validation preview; does not persist
- `POST /v1/ai/hint` — authenticated hints based only on stored verified solution steps
- `POST /v1/practice-sessions` and `GET /v1/practice-sessions/{session_id}` — opt-in server-managed practice sessions with durable expiry and resume
- `POST /v1/practice-sessions/{session_id}/answers` — transactional, server-graded session answers with idempotency
- `GET /v1/revision/due` — opt-in due-mistake revision queue (24-hour delay after an incorrect answer)
- `GET /v1/me/export` — paginated account data export for attempts or saved sessions

Open `http://127.0.0.1:8000/docs` for the OpenAPI schema.

## Mobile local run
```bash
cd mobile
npm install
npx expo start
```
The mobile app uses four persistent bottom tabs: Today, Learn, Practice and Progress. The Today dashboard gives beginners a clear next step; Learn introduces RRB NTPC and planned SSC CGL/CHSL paths plus the Nizamabad classroom offering; Practice runs source-verified timed questions; Progress shows saved analytics and revision priorities. Profile, service diagnostics and sign-out are reached from the top-right account control. Tab transitions and progress metric cards use native animations. Home shortcuts always expose new/restart test, analytics, weak-topic revision and service checks. Practice batches rotate through the published verified question bank using server-reported counts. Analytics includes accuracy, speed, topic performance and recent saved answer history. The Services page checks liveness, readiness, configuration, Prometheus metrics, question delivery and authenticated analytics/history endpoints. Live Supabase configuration and device-level testing are still required.

## Monitoring (local Prometheus + Grafana)
Docker and Docker Compose are required. From the repository root:
```bash
# Set a strong local Grafana password first
export GRAFANA_ADMIN_PASSWORD='replace-with-a-strong-local-password'
docker compose -f monitoring/docker-compose.yml up -d
```
- Grafana: http://localhost:3000
- Prometheus: http://localhost:9090
- Default local Grafana username: `admin`; password is the value you set in `GRAFANA_ADMIN_PASSWORD`.

The provisioned Grafana dashboard is named **Tayar.ai API Reliability**. Prometheus scrapes the public Render `/metrics` endpoint every 30 seconds. A metric chart may remain empty until Prometheus can reach the endpoint and the API receives requests. The endpoint is currently public and exposes aggregate operational metrics only; do not add personal data, tokens, prompts or secrets to metrics labels.

For a hosted Grafana/Prometheus setup, deploy the same scrape configuration to a reachable Prometheus instance and connect Grafana to that instance. This repository contains configuration; it does not itself provision a hosted Grafana account.

## Deploy
Render uses `render.yaml`. Configure the environment variables in the Render dashboard after linking the repository:
- `SUPABASE_URL` and `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY` (server-side only; used to read verified questions and fetch answer keys for grading; never expose it to the app)
- `LEARNER_SERVICES_ENABLED` (keep `false` until `backend/supabase/learner_services.sql` has been applied and cloud integration checks have passed)
- At least one AI key for AI hints: `GROQ_API_KEY`, `GEMINI_API_KEY`, or `CEREBRAS_API_KEY`
- Optional provider order and model overrides documented in `backend/app/main.py`

Never commit API keys. Never place a Supabase service-role key or AI key in the mobile app. Run `backend/supabase/schema.sql`, then `backend/supabase/seed_verified_math.sql`, and finally `backend/supabase/seed_assertions.sql` in Supabase SQL Editor to publish and validate 50 source-verified questions across twelve topics. The incremental `seed_verified_math_expansion.sql` adds the first 24-question expansion to an existing 14-question installation; `seed_verified_math_expansion_12.sql` adds twelve more questions and seven topics to an existing 38-question installation. Attempt writes use the signed-in user's access token and database RLS. The service-role key is used only server-side for verified-question reads and answer-key lookup; grading is server-side and question-list responses exclude answer keys.

## Cloud development (GitHub Codespaces)

Tayar.ai includes a browser-based development container. No local Node.js, Python, Java, Android Studio or SDK installation is required.

1. Open [Create Tayar.ai Codespace](https://codespaces.new/vikasvijigiri/tayar.ai?ref=main).
2. Choose the **2-core** machine to stay within the personal GitHub Free allowance.
3. Wait for the post-create setup to install the locked mobile dependencies and backend development requirements.
4. Start the API from the repository root:
   `cd backend && ../backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`.
5. In a second terminal, run `cd mobile && npm run typecheck && npm test`. Android device UI tests run in GitHub Actions because Codespaces does not support Android emulators or USB-connected phones.

Codespaces forwards API port 8000 and Expo Metro port 8081. Add development credentials only through GitHub Codespaces Secrets or the Codespaces environment; never put real credentials in repository files. Use a dedicated non-production Supabase project and test accounts.

**Important device-testing boundary:** Android emulators and USB-connected phones are not supported inside Codespaces. The committed GitHub Actions workflow runs Maestro against a hosted Android emulator. The physical-device workflow requires a separate self-hosted runner and is optional. Maestro MCP requires a reachable device; it is not configured as a misleading no-device MCP inside Codespaces. ChatGPT can continue making repository changes through the connected GitHub integration.

For a strict no-spend setup, keep Codespaces spending disabled or set the Codespaces budget to **$0**. GitHub Free personal accounts currently include 120 core-hours and 15 GB-month storage; a 2-core Codespace consumes two core-hours per active hour. Stop the Codespace when finished. See [GitHub Codespaces included usage](https://docs.github.com/en/codespaces/troubleshooting/troubleshooting-included-usage).

## Mobile QA

The mobile QA architecture is documented in [mobile/QA.md](mobile/QA.md). Maestro YAML flows live in [.maestro/](.maestro/). The Mobile E2E workflow builds a debug APK and runs Maestro smoke and input-validation flows on a GitHub-hosted Pixel 7 Pro / Android 15 emulator. A separate manual-only workflow runs the same smoke flows on a physical Android handset attached to a private self-hosted runner labelled self-hosted, linux and android-device. Authenticated navigation additionally requires TEST_PHONE and TEST_OTP secrets backed by a dedicated non-production Supabase test project.

The checked-in UI flows cover app launch, malformed-phone validation and authenticated navigation. They do not replace backend tests for grading, RLS, idempotency, token refresh or AI provider failure handling. See mobile/QA.md for the full scenario matrix and known gaps.

## CI/CD
Pushes and pull requests run backend tests, Ruff linting, coverage reporting, dependency audits, mobile type checking/smoke tests, and Android builds. The Android workflow uses the committed npm lockfile (`npm ci`), caches Gradle dependencies, verifies the APK package ID/signature/SHA-256, and fails if the APK exceeds 100 MiB. On `main`, the Mobile CD preview workflow reuses that same verified APK for emulator regression tests and optional Appetize upload instead of rebuilding it. Artifacts are available under Actions → workflow run → Artifacts for seven days. No public release is created automatically.

For a persistent production APK signature, create and back up a release keystore offline, then configure these repository Actions secrets: `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, and `ANDROID_KEY_PASSWORD`. Base64-encode the keystore file before storing it in `ANDROID_KEYSTORE_BASE64`. Never commit the keystore, put passwords in source control, or upload the private key as a build artifact. If the secrets are absent, CI creates a one-time QA signing key; that APK is installable for testing but cannot receive signed in-place upgrades.

## Current limitations
- The reviewed bank now has 50 source-verified questions across twelve quantitative topics. This is a smoke-test/early-access bank, not comprehensive coverage of the full RRB NTPC syllabus; continue expanding from the uploaded source PDFs before a broad public launch.
- Sign-up/sign-in UI, secure token storage/refresh, verified-question delivery, server-side grading and basic attempt summaries are implemented but require live Supabase integration tests before production use.
- Durable practice sessions, due-mistake revision and data export are implemented behind `LEARNER_SERVICES_ENABLED`; they require the learner-services migration and a staging rollout before production use.
- Account deletion is not automated yet. Export is available as a backend contract; deletion and retention approval remain release gates.
- Prometheus/Grafana configuration is committed, but hosted dashboards are not provisioned by these files alone.
- A passing build or unit test does not mean the app is production-ready. Verify live service configuration and test on real Android devices before publishing.
- Free-tier quotas, cold starts and usage limits may affect availability.


## Production readiness

The engineering release gates, current evidence and outstanding production blockers are tracked in [docs/engineering/production-readiness.md](docs/engineering/production-readiness.md). A passing build or isolated CI job is not a production-readiness approval.
