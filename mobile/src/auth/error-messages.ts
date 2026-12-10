export type AuthFlow = "phone_send" | "phone_verify" | "google";
type AuthErrorPayload = Record<string, unknown>;
function text(value: unknown): string {
  return typeof value === "string" ? value.toLowerCase() : "";
}
export function authErrorMessage(flow: AuthFlow, status: number, payload: AuthErrorPayload): string {
  const code = text(payload.error_code) || text(payload.code) || text(payload.error);
  const detail = [payload.msg, payload.message, payload.error_description, payload.error]
    .map(text).filter(Boolean).join(" ");
  if (status === 429 || code.includes("rate_limit") || code.includes("over_sms_send_rate_limit")) {
    return "Too many attempts. Wait a little before trying again.";
  }
  if (flow === "phone_send" && (code.includes("phone_provider_disabled")
    || detail.includes("unsupported phone provider") || detail.includes("phone provider is not enabled"))) {
    return "Phone sign-in is not configured yet. The app owner must enable Phone and configure an SMS provider in Supabase Auth.";
  }
  if (flow === "google" && (detail.includes("provider is not enabled")
    || detail.includes("unsupported provider") || code.includes("provider_disabled"))) {
    return "Google sign-in is not configured yet. The app owner must enable Google and add its OAuth credentials in Supabase Auth.";
  }
  if (flow === "phone_verify" && (status === 400 || status === 401)) {
    return "That verification code is invalid or expired. Request a new code and try again.";
  }
  if (flow === "phone_send" && (status === 400 || status === 401)) {
    return "Supabase rejected this phone number. Enter it with its country code (for India, start with +91) and try again.";
  }
  return "Sign-in failed. Please try again.";
}
