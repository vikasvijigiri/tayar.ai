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
  const { apiFetch, sessionAuthenticatedFetch } = require(path.join(output, "client.js"));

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

  const sessionContext = () => {
    let epoch = 1, token = "old-token", signouts = 0;
    const session = {
      currentEpoch: () => epoch,
      currentToken: () => token,
      refreshSession: async () => ({ accessToken: "new-token", permanent: false }),
      signOut: async () => { signouts += 1; epoch += 1; token = null; },
    };
    return { session, switchAccount: () => { epoch += 1; token = "other-user"; },
      clearToken: () => { token = null; }, signouts: () => signouts };
  };

  test("never falls back to an anonymous request when a session token is missing", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    const state = sessionContext();
    state.clearToken();
    let calls = 0;
    global.fetch = async () => { calls += 1; return new Response("unexpected"); };
    await assert.rejects(sessionAuthenticatedFetch("https://example.test/private", {}, 1000, state.session), /Sign in/);
    assert.equal(calls, 0);
  });

  test("rejects an old account's successful response", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    const state = sessionContext();
    global.fetch = async () => { state.switchAccount(); return new Response("old data"); };
    await assert.rejects(sessionAuthenticatedFetch("https://example.test/private", {}, 1000, state.session), /session changed/);
  });

  test("refreshes once and retries with rotated bearer and unchanged idempotency key", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    const state = sessionContext();
    const headers = [];
    global.fetch = async (_, init) => {
      headers.push([init.headers.get("Authorization"), init.headers.get("Idempotency-Key")]);
      return new Response("result", { status: headers.length === 1 ? 401 : 200 });
    };
    const result = await sessionAuthenticatedFetch("https://example.test/private", {
      method: "POST", headers: { "Idempotency-Key": "stable" },
    }, 1000, state.session);
    assert.equal(result.status, 200);
    assert.deepEqual(headers, [["Bearer old-token", "stable"], ["Bearer new-token", "stable"]]);
    assert.equal(state.signouts(), 0);
  });

  test("does not retry with a token from a stale refresh", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    const state = sessionContext();
    let calls = 0;
    global.fetch = async () => { calls += 1; return new Response("expired", { status: 401 }); };
    state.session.refreshSession = async () => { state.switchAccount(); return { accessToken: "new-token", permanent: false }; };
    await assert.rejects(sessionAuthenticatedFetch("https://example.test/private", {}, 1000, state.session), /session changed/);
    assert.equal(calls, 1);
    assert.equal(state.signouts(), 0);
  });

  test("rejects a successful retry if the account switches during that retry", async (t) => {
    const previousFetch = global.fetch;
    t.after(() => { global.fetch = previousFetch; });
    const state = sessionContext();
    let calls = 0;
    global.fetch = async () => {
      calls += 1;
      if (calls === 1) return new Response("expired", { status: 401 });
      state.switchAccount();
      return new Response("old data", { status: 200 });
    };
    await assert.rejects(sessionAuthenticatedFetch("https://example.test/private", {}, 1000, state.session), /session changed/);
    assert.equal(calls, 2);
    assert.equal(state.signouts(), 0);
  });
} finally {
  fs.rmSync(output, { recursive: true, force: true });
}
