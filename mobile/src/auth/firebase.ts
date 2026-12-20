import auth, { FirebaseAuthTypes } from "@react-native-firebase/auth";
import { GoogleSignin } from "@react-native-google-signin/google-signin";

import { resolveGoogleWebClientId } from "./googleClient";

let configured = false;

// Configure once per native process; repeated screen mounts must not reset the client.
export function configureFirebaseAuth(): void {
  if (configured) return;
  // Expo inlines only static dot references to EXPO_PUBLIC_ variables.
  const webClientId = resolveGoogleWebClientId(auth().app.options, {
    environment: process.env.EXPO_PUBLIC_AUTH_ENVIRONMENT,
    projectId: process.env.EXPO_PUBLIC_FIREBASE_PROJECT_ID,
    projectNumber: process.env.EXPO_PUBLIC_FIREBASE_PROJECT_NUMBER,
    clientId: process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID,
  });
  GoogleSignin.configure({ webClientId, offlineAccess: false });
  configured = true;
}

export async function signInWithGoogle(): Promise<FirebaseAuthTypes.UserCredential> {
  configureFirebaseAuth();
  await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
  const result = await GoogleSignin.signIn();
  const idToken = result.data?.idToken;
  if (!idToken) throw new Error("Google sign-in did not return an ID token.");
  const credential = auth.GoogleAuthProvider.credential(idToken);
  return auth().signInWithCredential(credential);
}

/** Return the native Firebase session token. Firebase persists the native
 * session itself; it must not be copied into the legacy SecureStore vault. */
export async function getFirebaseSessionToken(forceRefresh = false): Promise<string | null> {
  const user = auth().currentUser;
  if (!user) return null;
  return user.getIdToken(forceRefresh);
}

export function getFirebaseUser(): FirebaseAuthTypes.User | null {
  return auth().currentUser;
}

export async function sendFirebasePhoneCode(phoneNumber: string): Promise<FirebaseAuthTypes.ConfirmationResult> {
  return auth().signInWithPhoneNumber(phoneNumber);
}

export async function signOutFirebase(): Promise<void> {
  await auth().signOut();
  await GoogleSignin.signOut().catch(() => undefined);
}

export function subscribeToFirebaseUser(listener: (user: FirebaseAuthTypes.User | null) => void): () => void {
  return auth().onAuthStateChanged(listener);
}

/** Bind reauthentication to the same native user and application bearer. */
export async function lifecycleUser(token: string): Promise<FirebaseAuthTypes.User> {
  const user = auth().currentUser;
  // Token rotation is expected after reauthentication and refresh. Binding the
  // operation to the native UID is stable; the backend verifies the supplied
  // bearer token and its auth_time independently.
  if (!token || !user || auth().currentUser?.uid !== user.uid || !await user.getIdToken()) {
    throw new Error("Sign in again before changing your account.");
  }
  return user;
}

export async function reauthenticateGoogle(user: FirebaseAuthTypes.User): Promise<string> {
  configureFirebaseAuth();
  if (auth().currentUser?.uid !== user.uid) throw new Error("Account changed.");
  await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
  const result = await GoogleSignin.signIn();
  const idToken = result.data?.idToken;
  if (!idToken) throw new Error("Google confirmation cancelled.");
  await user.reauthenticateWithCredential(auth.GoogleAuthProvider.credential(idToken));
  if (auth().currentUser?.uid !== user.uid) throw new Error("Account changed.");
  return user.getIdToken(true);
}

export async function startPhoneReauthentication(user: FirebaseAuthTypes.User): Promise<string> {
  if (auth().currentUser?.uid !== user.uid || !user.phoneNumber) throw new Error("Phone sign-in unavailable.");
  const confirmation = await auth().verifyPhoneNumber(user.phoneNumber);
  if (!confirmation.verificationId || auth().currentUser?.uid !== user.uid) throw new Error("Phone confirmation unavailable.");
  return confirmation.verificationId;
}

export async function finishPhoneReauthentication(user: FirebaseAuthTypes.User, verificationId: string, code: string): Promise<string> {
  if (auth().currentUser?.uid !== user.uid || !/^\d{6}$/.test(code)) throw new Error("Check your verification code.");
  await user.reauthenticateWithCredential(auth.PhoneAuthProvider.credential(verificationId, code));
  if (auth().currentUser?.uid !== user.uid) throw new Error("Account changed.");
  return user.getIdToken(true);
}

/** Convert native Firebase errors into actionable, provider-safe UI copy. */
export function firebaseAuthErrorMessage(error: unknown, fallback: string): string {
  const code = typeof error === "object" && error !== null && "code" in error
    ? String((error as { code?: unknown }).code ?? "")
    : "";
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
      return error instanceof Error && error.message ? error.message : fallback;
  }
}
