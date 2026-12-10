const DEFAULT_REQUEST_TIMEOUT_MS = 30000;

const SAFE_RETRY_STATUSES = new Set([502, 503, 504]);

function retryDelayMs(response: Response | null, attempt: number): number {
  const retryAfter = response?.headers.get("Retry-After");
  if (retryAfter) {
    const seconds = Number(retryAfter);
    if (Number.isFinite(seconds)) return Math.max(0, Math.min(seconds * 1000, 2000));
    const dateDelay = Date.parse(retryAfter) - Date.now();
    if (Number.isFinite(dateDelay)) return Math.max(0, Math.min(dateDelay, 2000));
  }
  return Math.min(250 * 2 ** attempt + Math.floor(Math.random() * 150), 1200);
}

export async function apiFetch(
  url: string,
  init: Parameters<typeof fetch>[1] = {},
  timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
): Promise<Response> {
  const method = String(init.method || "GET").toUpperCase();
  // Only retry safe reads. Mutations (especially answer submissions) must be retried
  // by their caller with the same idempotency key, never blindly replayed here.
  const retryable = method === "GET" || method === "HEAD";
  const maxAttempts = retryable ? 3 : 1;

  for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), timeoutMs);
    let response: Response | null = null;
    try {
      response = await fetch(url, { ...init, signal: controller.signal });
      if (
        retryable
        && attempt < maxAttempts - 1
        && SAFE_RETRY_STATUSES.has(response.status)
      ) {
        try { await response.body?.cancel(); } catch { /* Release a failed upstream response if supported. */ }
        await new Promise((resolve) => setTimeout(resolve, retryDelayMs(response, attempt)));
        continue;
      }
      return response;
    } catch (error) {
      if (!retryable || attempt >= maxAttempts - 1) throw error;
      await new Promise((resolve) => setTimeout(resolve, retryDelayMs(null, attempt)));
    } finally {
      clearTimeout(timeout);
    }
  }
  throw new Error("Network request could not be completed.");
}

export const DEFAULT_REQUEST_TIMEOUT_MS_FOR_TESTS = DEFAULT_REQUEST_TIMEOUT_MS;
