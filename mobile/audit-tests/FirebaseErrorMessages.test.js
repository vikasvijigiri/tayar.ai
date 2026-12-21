import { firebaseAuthErrorMessage } from "../src/auth/errorMessages";

const fallback = "Sign-in failed. Please try again.";

describe("native Firebase auth diagnostics", () => {
  test.each([
    ["auth/operation-not-allowed", "This sign-in method is not enabled for this app. Please contact support."],
    ["auth/invalid-phone-number", "Enter a valid Indian mobile number."],
    ["auth/too-many-requests", "Too many attempts. Please wait and try again later."],
    ["auth/quota-exceeded", "Too many attempts. Please wait and try again later."],
    ["auth/network-request-failed", "Network unavailable. Check your connection and try again."],
    ["auth/invalid-verification-code", "That code is incorrect. Check the SMS and try again."],
    ["auth/code-expired", "That code expired. Request a new code."],
    ["auth/user-disabled", "This account is unavailable. Contact support if this is unexpected."],
    ["auth/account-exists-with-different-credential", "An account already exists with another sign-in method."],
    ["auth/sign-in-cancelled", "Sign-in was cancelled."],
    ["auth/cancelled-popup-request", "Sign-in was cancelled."],
  ])("uses actionable fixed copy for %s", (code, message) => {
    expect(firebaseAuthErrorMessage(Object.assign(new Error("provider-only internal detail"), { code }), fallback)).toBe(message);
  });

  test.each([
    new Error("provider-only internal detail"),
    Object.assign(new Error("provider-only internal detail"), { code: "auth/unknown" }),
    { code: "auth/unknown", message: "provider-only internal detail" },
    { code: 123, message: "provider-only internal detail" },
    { code: { toString() { throw new Error("should not coerce"); } } },
    null,
    undefined,
    "provider-only internal detail",
  ])("never exposes unknown or untrusted provider details", (error) => {
    expect(firebaseAuthErrorMessage(error, fallback)).toBe(fallback);
  });

  test("retains caller-specific fallback text", () => {
    expect(firebaseAuthErrorMessage(new Error("unknown"), "Could not send code.")).toBe("Could not send code.");
    expect(firebaseAuthErrorMessage(new Error("unknown"), "Code verification failed.")).toBe("Code verification failed.");
  });
});
