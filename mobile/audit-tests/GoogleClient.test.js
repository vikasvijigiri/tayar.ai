import { resolveGoogleWebClientId } from "../src/auth/googleClient";

const productionNative = {
  projectId: "production-project",
  appId: "1:1019590571254:android:abc123",
  messagingSenderId: "1019590571254",
};
const qaNative = {
  projectId: "isolated-qa",
  appId: "1:2:android:abc123",
  messagingSenderId: "2",
};
const qaBuild = {
  environment: "qa",
  projectId: "isolated-qa",
  projectNumber: "2",
  clientId: "2-qa.apps.googleusercontent.com",
};
const productionClientId = "1019590571254-v9ak211tps2dlstmbiiovh3vtb7jkv7c.apps.googleusercontent.com";

describe("native Google OAuth project isolation", () => {
  test("retains the established production OAuth client", () => {
    expect(resolveGoogleWebClientId(productionNative, {})).toBe(productionClientId);
    expect(resolveGoogleWebClientId(productionNative, { environment: "production" })).toBe(productionClientId);
  });

  test("accepts only the explicit QA client with matching native project", () => {
    expect(resolveGoogleWebClientId(qaNative, qaBuild)).toBe(qaBuild.clientId);
  });

  test("never falls back to production from a native QA app", () => {
    expect(() => resolveGoogleWebClientId(qaNative, {})).toThrow();
    expect(() => resolveGoogleWebClientId(qaNative, { environment: "production" })).toThrow();
  });

  test.each(["projectId", "projectNumber", "clientId"])("rejects absent QA %s", (key) => {
    expect(() => resolveGoogleWebClientId(qaNative, { ...qaBuild, [key]: undefined })).toThrow();
  });

  test.each([
    { projectId: "unrelated-project" },
    { projectNumber: "3" },
    { clientId: productionClientId },
    { clientId: "1019590571254-different.apps.googleusercontent.com" },
    { clientId: "bad-client" },
    { clientId: "2-qa.apps.googleusercontent.com\n" },
  ])("rejects incorrect QA app or OAuth assignment: %p", (override) => {
    expect(() => resolveGoogleWebClientId(qaNative, { ...qaBuild, ...override })).toThrow();
  });

  test("rejects production app relabelled as QA", () => {
    expect(() => resolveGoogleWebClientId(productionNative, {
      ...qaBuild,
      projectId: productionNative.projectId,
      projectNumber: productionNative.messagingSenderId,
    })).toThrow();
  });

  test("rejects contradictory or malformed native project identity", () => {
    expect(() => resolveGoogleWebClientId({ ...qaNative, messagingSenderId: "3" }, qaBuild)).toThrow();
    expect(() => resolveGoogleWebClientId({ ...qaNative, appId: "malformed" }, qaBuild)).toThrow();
  });

  test("fails closed for partial production overrides or unexpected environment", () => {
    expect(() => resolveGoogleWebClientId(productionNative, { clientId: qaBuild.clientId })).toThrow();
    expect(() => resolveGoogleWebClientId(productionNative, { environment: "other" })).toThrow();
  });
});
