# Tayar.ai mobile and cloud QA

## Recommended architecture

| Layer | Tool | Responsibility |
|---|---|---|
| Cloud development | GitHub Codespaces | Browser-based editor, Node 22, Python 3.12, Java 17, API development and mobile source work |
| Repository automation | GitHub Actions | Builds APKs, runs backend/mobile checks and starts a hosted Android emulator |
| UI automation | Maestro CLI and YAML | Deterministic smoke, validation and authenticated navigation tests |
| Browser-streamed Android preview | Appetize | Uploads a release APK and launches it in a browser-based Android emulator for interactive visual checks |
| Assistant-to-repository work | Connected GitHub integration | ChatGPT can inspect, edit and commit repository files without access to a personal laptop |
| Optional diagnostics | Manos MCP | Add later only if we need interactive device logs, network capture or accessibility exploration |

**Important:** Android emulators and USB-connected phones are not supported inside GitHub Codespaces. Do not try to install a nested emulator there. The default, free-first device test path is the GitHub-hosted Android emulator in `.github/workflows/mobile-e2e.yml`. Appetize is a separate browser-streamed preview; its free tier currently provides 30 streaming minutes per month and limits each session to 3 minutes. Maestro MCP is useful when an MCP client has a live ADB-accessible device; it is not configured as a no-device MCP in Codespaces. Maestro Cloud is optional and may require a paid plan.

## Start the cloud development environment

1. Open [Tayar.ai Codespaces](https://codespaces.new/vikasvijigiri/tayar.ai?ref=main).
2. Select the 2-core machine.
3. Wait for `.devcontainer/post-create.sh` to install the backend development requirements and locked mobile dependencies.
4. Start the API from the repository root:

   ```bash
   cd backend
   ../backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

5. In a second terminal, run mobile source checks:

   ```bash
   cd mobile
   npm run typecheck
   npm test
   npx expo install --check
   ```

Codespaces forwards port 8000 for FastAPI and 8081 for Expo Metro. Codespaces is the cloud editing/build-preparation environment; Android UI tests run in GitHub Actions.

For a strict no-spend setup, keep Codespaces spending disabled or set the Codespaces budget to $0. GitHub Free personal accounts currently include 120 core-hours and 15 GB-month storage; a 2-core Codespace uses two core-hours per active hour. Stop the Codespace when finished. See [GitHub's included usage documentation](https://docs.github.com/en/codespaces/troubleshooting/troubleshooting-included-usage).

## Maestro installation and MCP

Maestro CLI includes its MCP server. Install it only in an environment that has Java 17+ and a reachable Android emulator/device:

```bash
curl -fsSL "https://get.maestro.mobile.dev" | bash
export PATH="$HOME/.maestro/bin:$PATH"
maestro --version
maestro mcp
```

Register the MCP server in a compatible coding agent using:

```json
{
  "mcpServers": {
    "maestro": {
      "command": "maestro",
      "args": ["mcp"]
    }
  }
}
```

For Codex CLI, the equivalent `~/.codex/config.toml` entry is:

```toml
[mcp_servers.maestro]
command = "maestro"
args = ["mcp"]
```

Restart the coding agent after changing MCP configuration. The MCP needs a live device visible to ADB. Codespaces does not provide that device, so use the hosted-emulator GitHub Actions workflow for this project. Do not expose ADB over a public network.

Manos MCP is intentionally optional. If later needed in a Linux environment with an attached test device, install it with `npm install -g manos-mcp`, then run `manos doctor` and `manos devices`. It adds exploratory diagnostics, logs, network capture and accessibility inspection; it is not required for the current automated suite.

## GitHub Actions: hosted Android emulator

The Mobile E2E workflow:

- Builds an x86_64 release APK with the JavaScript bundle embedded, so Maestro can launch the app without a separate Metro server.
- Uploads the installable APK as the `tayar-android-release-apk` artifact for 14 days.
- Starts a Pixel 2 / Android 15 (API 35) x86_64 AOSP emulator with KVM hardware acceleration using `reactivecircus/android-emulator-runner`.
- Installs Maestro CLI.
- Runs the smoke and malformed-phone validation flows; the validation flow dismisses the keyboard before checking the visible error.
- Runs authenticated navigation only when both test secrets are configured.
- Runs a checked-in Bash harness that waits for Android framework readiness, then uploads JUnit results, filtered Android logs and a final screenshot. Keeping the multi-line control flow in a repository script avoids shell truncation in the emulator action's single-command script input.

Default smoke and validation tests do not need paid Maestro Cloud or any credentials. The emulator is ephemeral and runs only during the GitHub Actions job.

### Appetize: interactive browser preview

After the Android APK workflow passes on `main`, the Mobile CD preview workflow reuses that verified APK for emulator checks and can upload it to Appetize, publishing a browser launch link in the GitHub Actions summary. Pull requests continue to run the standalone Mobile E2E workflow.

One-time setup in the GitHub repository:

1. Create a free account at [Appetize](https://appetize.io/), then create an API token under **Organization → API Token**. Appetize documents API-token authentication using the `X-API-KEY` header.
2. In GitHub, open **Settings → Secrets and variables → Actions**.
3. Add repository secret `APPETIZE_API_TOKEN` with the API token.
4. Optionally add repository secret `APPETIZE_PUBLIC_KEY`. Leave it absent for the first upload; the action creates an Appetize app and exposes its public key in the workflow summary. Then save that key as `APPETIZE_PUBLIC_KEY` so later builds update the same app instead of creating new apps.
5. Add repository variable `APPETIZE_PREVIEW_ENABLED` with value `true`.

The Appetize upload runs only for successful non-PR runs on the `main` branch (push or manual workflow dispatch), never for pull-request code or manually dispatched feature branches. The token is not required for GitHub-hosted emulator tests or APK artifact creation. The Appetize action is pinned to a commit SHA.

Appetize's published Free plan currently lists 30 streaming minutes per month, two active devices and a 3-minute session limit. Treat it as a quick visual preview, not a substitute for automated Maestro tests or full-device compatibility testing. See [Appetize pricing](https://appetize.io/pricing), [uploading apps](https://docs.appetize.io/platform/app-management/uploading-apps) and [REST API](https://docs.appetize.io/rest-api).

### Optional authenticated journey

Use a separate, non-production Firebase project and dedicated test user. Add these GitHub Actions repository secrets:

- `TEST_PHONE`: dedicated test phone in E.164 format.
- `TEST_OTP`: fixed test OTP supported by that test project.

Never use personal OTPs or production learner accounts. Do not place secrets in the repository, Codespaces files, screenshots, logs or mobile bundle. The default smoke suite continues to run if these optional secrets are absent.

## Physical Android device (optional)

A physical device is not required for the cloud-first workflow. If later needed, register a private self-hosted GitHub Actions runner with labels `self-hosted`, `linux`, `android-device`, connect a dedicated test handset and authorize it with ADB. The manual-only workflow at `.github/workflows/physical-android.yml` builds, installs and runs the smoke/validation flows. Keep the runner private and restrict its repository access. Never expose ADB to the public internet.

## Checked-in flow inventory

- `.maestro/smoke.yaml`: launches the app and checks the unauthenticated entry controls.
- `.maestro/auth-validation.yaml`: enters a malformed phone number and checks local validation.
- `.maestro/authenticated-navigation.yaml`: signs in with the dedicated test account, visits Today/Learn/Practice/Progress/Services and signs out.
- `.maestro/config.yaml`: selects flows, controls execution order and artifact output.

## Full test scenario matrix

### Authentication and session
- Valid, malformed, invalid and expired phone/OTP combinations.
- Resend cooldown, provider rate limiting and retry.
- Session persistence after relaunch.
- Token refresh, revoked refresh token and secure sign-out.
- Google OAuth success, cancellation and failure.

### Navigation and UI
- Cold launch, warm launch and app relaunch.
- Today, Learn, Practice, Progress and Services navigation.
- Keyboard visibility, small screens, large font scale, long content and scroll boundaries.
- Accessibility labels, touch target size, contrast and TalkBack focus order.

### Practice and source integrity
- Only source-verified questions appear in learner practice.
- Preserve exact question wording, numbers, units and original options.
- Verify question-list API responses never contain `answer_key`.
- Preserve question source PDF/page/shift metadata.
- Test empty bank, malformed payload, pagination and timeouts.
- Option selection, submit, correct/incorrect feedback, next question and timer expiry/reset.
- Retry the same answer after a simulated timeout and verify idempotency (one saved attempt).

### Analytics and persistence
- Zero-attempt state and populated progress summary.
- Topic accuracy, speed and recent history.
- Persistence after relaunch and user-data isolation under RLS.

### Hints and network resilience
- Successful hint, cache hit, provider timeout, 429 and 500.
- Offline launch, reconnect, slow network and connection loss during submission.
- API 401/403/404/429/500 handling and retry behaviour.

### Reliability and security
- Background/foreground, force-stop during practice and repeated navigation.
- Crash/ANR inspection.
- No passwords, OTPs, tokens, answer keys, service-role keys or AI-provider keys in logs or APK.
- Authenticated writes and RLS isolation.

## Source-integrity rule

Questions used in fixtures and UI tests must be verified directly against the uploaded railway exam PDFs. Never fabricate or paraphrase an exam question, silently alter an option or answer key, or claim repetition without source evidence. AI hints may explain stored solution steps but must never modify the authoritative answer key.

## Current limitations

- Checked-in UI flows are a starter regression suite, not full end-to-end acceptance coverage.
- The authenticated journey needs a dedicated test Firebase project and fixed test OTP configuration.
- Google OAuth, live SMS delivery, provider-failure handling and Firestore user-isolation require dedicated integration fixtures.
- Codespaces does not run Android emulators or attach USB phones. The GitHub-hosted emulator workflow covers the default cloud test path.
- Physical-device testing requires a separate private self-hosted runner and is optional.
- Maestro Cloud is an optional paid expansion for additional device/OS coverage.

## Release evidence gate

A green workflow is not equivalent to a green build job. Before promotion, require the exact candidate SHA, a completed native APK job, APK SHA-256, JUnit smoke/authentication results, authenticated navigation against a dedicated test environment, and human-reviewed screenshot baselines. Set REQUIRE_AUTHENTICATED_E2E=true in a dedicated release-acceptance environment; never supply production accounts or OTPs. The ordinary unauthenticated PR smoke remains intentionally separate.

Do not replace approved screenshot baselines automatically. Treat absent screenshots, skipped jobs and cancelled jobs as unverified. Keep the release candidate frozen until the complete evidence bundle is available.
