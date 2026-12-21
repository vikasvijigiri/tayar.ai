/** Convert native Firebase errors into actionable, provider-safe UI copy. */
export function firebaseAuthErrorMessage(error: unknown, fallback: string): string {
  const candidate = typeof error === "object" && error !== null && "code" in error
    ? (error as { code?: unknown }).code
    : null;
  const code = typeof candidate === "string" ? candidate : "";
  switch (code) {
    case "auth/operation-not-allowed":
      return "This sign-in method is not enabled for this app. Please contact support.";
    case "auth/invalid-phone-number":
      return "Enter a valid Indian mobile number.";
    case "auth/too-many-requests":
    case "auth/quota-exceeded":
      return "Too many attempts. Please wait and try again later.";
    case "auth/network-request-failed":
      return "Network unavailable. Check your connection and try again.";
    case "auth/invalid-verification-code":
      return "That code is incorrect. Check the SMS and try again.";
    case "auth/code-expired":
      return "That code expired. Request a new code.";
    case "auth/user-disabled":
      return "This account is unavailable. Contact support if this is unexpected.";
    case "auth/account-exists-with-different-credential":
      return "An account already exists with another sign-in method.";
    case "auth/sign-in-cancelled":
    case "auth/cancelled-popup-request":
      return "Sign-in was cancelled.";
    default:
      // SDK and server messages may contain provider internals or user data.
      // Only caller-supplied UI fallback text is allowed for unknown codes.
      return fallback;
  }
}
