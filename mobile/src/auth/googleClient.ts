// Public OAuth registration for the current production Firebase project.
// It is not a credential. The native production project number is independently
// checked before this fallback is ever used.
const PRODUCTION_WEB_CLIENT_ID = "1019590571254-v9ak211tps2dlstmbiiovh3vtb7jkv7c.apps.googleusercontent.com";
const PRODUCTION_PROJECT_NUMBER = "1019590571254";
const WEB_CLIENT_ID = /^[0-9]+-[a-z0-9-]+\.apps\.googleusercontent\.com$/;

type NativeFirebaseOptions = {
  projectId?: string;
  appId?: string;
  messagingSenderId?: string;
};

type BuildAuthOptions = {
  environment?: string;
  projectId?: string;
  projectNumber?: string;
  clientId?: string;
};

/** Resolve public OAuth configuration only after checking the native project.
 * A misconfigured QA/shadow build must never fall back to production OAuth. */
export function resolveGoogleWebClientId(native: NativeFirebaseOptions, build: BuildAuthOptions): string {
  const nativeProjectNumber = native.appId?.match(/^1:([0-9]+):(?:android|ios|web):[a-zA-Z0-9]+$/)?.[1];
  if (!nativeProjectNumber || native.appId?.trim() !== native.appId || (native.messagingSenderId !== undefined && native.messagingSenderId !== nativeProjectNumber)) {
    throw new Error("Google sign-in unavailable: invalid native Firebase project configuration.");
  }

  if (build.environment === "qa") {
    if (!build.projectId || native.projectId !== build.projectId
      || build.projectNumber !== nativeProjectNumber
      || nativeProjectNumber === PRODUCTION_PROJECT_NUMBER
      || !build.clientId || build.clientId.trim() !== build.clientId || !WEB_CLIENT_ID.test(build.clientId)
      || build.clientId.startsWith(PRODUCTION_PROJECT_NUMBER + "-")) {
      throw new Error("Google sign-in unavailable: isolated QA OAuth configuration is invalid.");
    }
    return build.clientId;
  }

  // A normal build uses the existing production registration. Partial or
  // unexpected environment overrides, or any other native project, fail closed.
  if ((build.environment !== undefined && build.environment !== "production")
    || build.projectId !== undefined || build.projectNumber !== undefined || build.clientId !== undefined
    || nativeProjectNumber !== PRODUCTION_PROJECT_NUMBER) {
    throw new Error("Google sign-in unavailable: unexpected Firebase environment.");
  }
  return PRODUCTION_WEB_CLIENT_ID;
}
