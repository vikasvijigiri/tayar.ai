const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "..");
const output = path.join(root, ".auth-test-build");
try {
  execFileSync("npx", ["--no-install", "tsc", "--ignoreConfig", "--strict", "--target", "ES2020",
    "--module", "commonjs", "--lib", "ES2020,DOM", "--outDir", output, "src/auth/error-messages.ts"],
    { cwd: root, stdio: "inherit" });
  const { authErrorMessage } = require(path.join(output, "error-messages.js"));
  assert.match(authErrorMessage("phone_send", 400, { error_code: "phone_provider_disabled", msg: "400: Unsupported phone provider" }), /enable Phone and configure an SMS provider/i);
  assert.match(authErrorMessage("google", 400, { error: "validation_failed", error_description: "provider is not enabled" }), /enable Google and add its OAuth credentials/i);
  assert.match(authErrorMessage("phone_verify", 400, { error_code: "otp_expired" }), /invalid or expired/i);
  assert.match(authErrorMessage("phone_send", 429, { error_code: "over_sms_send_rate_limit" }), /Too many attempts/i);
  assert.match(authErrorMessage("phone_send", 400, { msg: "Invalid phone number" }), /country code/i);
  console.log("Auth provider diagnostics tests passed.");
} finally { fs.rmSync(output, { recursive: true, force: true }); }
