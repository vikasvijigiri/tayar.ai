const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");

const root = path.resolve(__dirname, "..");
const output = path.join(root, ".test-build");

try {
  execFileSync("npx", [
    "--no-install", "tsc", "--ignoreConfig", "--strict", "--target", "ES2020",
    "--module", "commonjs", "--lib", "ES2020,DOM", "--outDir", output, "src/api/client.ts",
  ], { cwd: root, stdio: "inherit" });
  const { apiFetch } = require(path.join(output, "client.js"));

  test("retries transient GET responses and returns the successful response", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    let calls = 0;
    global.fetch = async () => {
      calls += 1;
      return calls === 1
        ? new Response("temporary", { status: 503, headers: { "Retry-After": "0" } })
        : new Response("ok", { status: 200 });
    };
    const response = await apiFetch("https://example.test/questions", {}, 1000);
    assert.equal(response.status, 200);
    assert.equal(await response.text(), "ok");
    assert.equal(calls, 2);
  });

  test("does not retry answer-submission POST requests", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    let calls = 0;
    global.fetch = async () => {
      calls += 1;
      return new Response("upstream unavailable", { status: 503 });
    };
    const response = await apiFetch("https://example.test/answer", {
      method: "POST",
      headers: { "Idempotency-Key": "stable-test-key" },
      body: JSON.stringify({ answer_given: "A" }),
    }, 1000);
    assert.equal(response.status, 503);
    assert.equal(calls, 1);
  });

  test("retries transient GET transport errors within the bounded attempt count", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    let calls = 0;
    global.fetch = async () => {
      calls += 1;
      if (calls < 2) throw new Error("temporary network failure");
      return new Response("ok", { status: 200 });
    };
    const response = await apiFetch("https://example.test/health", {}, 1000);
    assert.equal(response.status, 200);
    assert.equal(calls, 2);
  });
} finally {
  fs.rmSync(output, { recursive: true, force: true });
}
