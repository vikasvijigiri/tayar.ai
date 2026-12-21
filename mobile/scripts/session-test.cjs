const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const root = path.resolve(__dirname, "..");
const output = path.join(root, ".session-test-build");
execFileSync("npx", ["--no-install", "tsc", "--ignoreConfig", "--strict", "--target", "ES2020",
  "--module", "commonjs", "--lib", "ES2020,DOM", "--outDir", output, "src/auth/session.ts"],
{ cwd: root, stdio: "inherit" });
const { SessionVault, oauthCode, isPermanentFirebaseSessionError } = require(path.join(output, "session.js"));
fs.rmSync(output, { recursive: true, force: true });

function deferred() {
  let resolve;
  const promise = new Promise(r => { resolve = r; });
  return { promise, resolve };
}
function storage() {
  const values = new Map();
  return { values, getItemAsync: async key => values.get(key) || null,
    setItemAsync: async (key, value) => { values.set(key, value); },
    deleteItemAsync: async key => { values.delete(key); } };
}
const session = suffix => ({ access_token: `access-${suffix}`, refresh_token: `refresh-${suffix}` });

test("sign-out during refresh storage cannot resurrect the old session", async () => {
  const store = storage();
  const started = deferred(), release = deferred();
  const originalSet = store.setItemAsync;
  store.setItemAsync = async (key, value) => {
    if (key === "tayar_refresh_token") { started.resolve(); await release.promise; }
    await originalSet(key, value);
  };
  const vault = new SessionVault(store);
  let epoch = 0;
  const commits = [];
  const saving = vault.save(session("old"), () => epoch === 0, s => commits.push(s));
  await started.promise;
  epoch++;
  const cleared = vault.clear();
  release.resolve();
  assert.equal(await saving, false);
  await cleared;
  assert.equal(store.values.size, 0);
  assert.deepEqual(commits, []);
});

test("stale cleanup cannot erase a newer account login", async () => {
  const store = storage();
  const started = deferred(), release = deferred();
  const originalSet = store.setItemAsync;
  store.setItemAsync = async (key, value) => {
    if (value === "refresh-old") { started.resolve(); await release.promise; }
    await originalSet(key, value);
  };
  const vault = new SessionVault(store);
  let epoch = 0;
  const commits = [];
  const old = vault.save(session("old"), () => epoch === 0, s => commits.push(s));
  await started.promise;
  epoch++;
  const cleared = vault.clear();
  const fresh = vault.save(session("new"), () => epoch === 1, s => commits.push(s));
  release.resolve();
  await Promise.all([old, cleared, fresh]);
  assert.deepEqual(await vault.read(), ["access-new", "refresh-new"]);
  assert.deepEqual(commits, [session("new")]);
});

test("partial storage failure clears both tokens and queue remains usable", async () => {
  const store = storage();
  const originalSet = store.setItemAsync;
  store.setItemAsync = async (key, value) => {
    if (value === "access-bad") throw new Error("storage failure");
    await originalSet(key, value);
  };
  const vault = new SessionVault(store);
  await assert.rejects(vault.save(session("bad"), () => true, () => assert.fail()));
  assert.equal(store.values.size, 0);
  assert.equal(await vault.save(session("good"), () => true, () => {}), true);
  assert.deepEqual(await vault.read(), ["access-good", "refresh-good"]);
});

test("stale network completions and empty sessions never write credentials", async () => {
  const store = storage();
  const vault = new SessionVault(store);
  assert.equal(await vault.save(session("old"), () => false, () => assert.fail()), false);
  await assert.rejects(vault.save({ access_token: "", refresh_token: "x" }, () => true, () => {}));
  assert.equal(store.values.size, 0);
});

test("OAuth accepts only the exact redirect and one nonempty authorization code", () => {
  const expected = "tayarai://auth/callback";
  assert.equal(oauthCode(expected + "?code=valid", expected), "valid");
  for (const url of ["evil://auth/callback?code=x", "tayarai://evil/callback?code=x",
    "tayarai://auth/wrong?code=x", expected + "?code=a&code=b", expected + "?code=",
    expected + "?code=x#error", expected + "?error=access_denied&code=x",
    "tayarai://user@auth/callback?code=x"]) {
    assert.throws(() => oauthCode(url, expected), url);
  }
});

test("transient Firebase errors retain the native session; definitive revocation logs out", () => {
  for (const code of ["auth/network-request-failed", "auth/too-many-requests", "auth/internal-error", "auth/unknown"]) {
    assert.equal(isPermanentFirebaseSessionError({code}), false, code);
  }
  for (const error of [undefined, null, new Error("network"), {code: 503}]) {
    assert.equal(isPermanentFirebaseSessionError(error), false);
  }
  for (const code of ["auth/user-disabled", "auth/user-not-found", "auth/user-token-expired", "auth/invalid-user-token", "auth/id-token-revoked", "auth/invalid-refresh-token"]) {
    assert.equal(isPermanentFirebaseSessionError({code}), true, code);
  }
});
