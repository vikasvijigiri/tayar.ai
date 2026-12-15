import { apiFetch } from "./client";

export type LifecycleAction = "deletion" | "recovery";
export type LifecycleReceipt = { request_id: string; status: "pending" | "review" };
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// The caller must retain the same request key for retries and supply a freshly
// reauthenticated Firebase token; token refresh alone is not reauthentication.
export async function submitLifecycleRequest(
  base: string, token: string, action: LifecycleAction, key: string, confirmation: string,
): Promise<LifecycleReceipt> {
  const expected = action === "deletion" ? "DELETE MY ACCOUNT" : "REQUEST ACCOUNT RECOVERY";
  if (!base.startsWith("https://") || !token || !UUID.test(key) || confirmation !== expected) {
    throw new Error("Invalid account request.");
  }
  const response = await apiFetch(base.replace(/\/+$/, "") + "/v1/me/" + action + "-requests", {
    method: "POST",
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json", "Idempotency-Key": key },
    body: JSON.stringify({ confirmation }),
  });
  if (response.status === 403) throw new Error("Recent sign-in or account review required.");
  if (response.status !== 202) throw new Error("Request not confirmed. Retry with the same request key.");
  const receipt = await response.json();
  const status = action === "deletion" ? "pending" : "review";
  if (!receipt || typeof receipt !== "object" || Object.keys(receipt).length !== 2 ||
      typeof receipt.request_id !== "string" || !UUID.test(receipt.request_id) || receipt.status !== status) {
    throw new Error("Invalid account request receipt.");
  }
  return { request_id: receipt.request_id, status };
}
