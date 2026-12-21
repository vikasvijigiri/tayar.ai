export type Session = { access_token: string; refresh_token: string };
type Storage = {
  getItemAsync(key: string): Promise<string | null>;
  setItemAsync(key: string, value: string): Promise<void>;
  deleteItemAsync(key: string): Promise<void>;
};

// Serialize token mutations so an old refresh cannot overwrite a newer login,
// and stale cleanup cannot delete that newer login's tokens.
export class SessionVault {
  private pending: Promise<unknown> = Promise.resolve();
  constructor(private storage: Storage) {}

  private enqueue<T>(operation: () => Promise<T>): Promise<T> {
    const result = this.pending.then(operation, operation);
    this.pending = result.catch(() => undefined);
    return result;
  }

  private async erase(): Promise<void> {
    const results = await Promise.allSettled([
      this.storage.deleteItemAsync("tayar_access_token"),
      this.storage.deleteItemAsync("tayar_refresh_token"),
    ]);
    if (results.some(result => result.status === "rejected")) {
      throw new Error("Secure session cleanup failed. Please retry sign-out.");
    }
  }

  read(): Promise<[string | null, string | null]> {
    return this.enqueue(() => Promise.all([
      this.storage.getItemAsync("tayar_access_token"),
      this.storage.getItemAsync("tayar_refresh_token"),
    ]));
  }

  clear(): Promise<void> { return this.enqueue(() => this.erase()); }

  save(data: { access_token?: unknown; refresh_token?: unknown },
       isCurrent: () => boolean, commit: (session: Session) => void): Promise<boolean> {
    if (typeof data.access_token !== "string" || !data.access_token
        || typeof data.refresh_token !== "string" || !data.refresh_token) {
      return Promise.reject(new Error("Sign-in did not return a valid session."));
    }
    const session = data as Session;
    return this.enqueue(async () => {
      if (!isCurrent()) return false;
      try {
        await this.storage.setItemAsync("tayar_refresh_token", session.refresh_token);
        await this.storage.setItemAsync("tayar_access_token", session.access_token);
        if (!isCurrent()) { await this.erase(); return false; }
        commit(session);
        return true;
      } catch (error) {
        await this.erase();
        throw error;
      }
    });
  }
}

export function oauthCode(callback: string, expectedRedirect: string): string {
  const actual = new URL(callback);
  const expected = new URL(expectedRedirect);
  if (actual.protocol !== expected.protocol || actual.host !== expected.host
      || actual.pathname !== expected.pathname || actual.username || actual.password
      || actual.hash || actual.searchParams.has("error")
      || actual.searchParams.has("error_description")) {
    throw new Error("Google sign-in returned an unexpected callback.");
  }
  const codes = actual.searchParams.getAll("code");
  if (codes.length !== 1 || !codes[0].trim()) {
    throw new Error("Google sign-in returned no valid authorization code.");
  }
  return codes[0];
}

/** Only definitive Firebase revocation/invalid-user errors end a session.
 * Transport failures, rate limits and unknown SDK errors are retryable. */
export function isPermanentFirebaseSessionError(error: unknown): boolean {
  const code = typeof error === "object" && error !== null && "code" in error
    ? (error as { code?: unknown }).code : null;
  return typeof code === "string" && [
    "auth/user-disabled", "auth/user-not-found", "auth/user-token-expired",
    "auth/invalid-user-token", "auth/id-token-revoked", "auth/invalid-refresh-token",
  ].includes(code);
}
