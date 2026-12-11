import auth, { FirebaseAuthTypes } from "@react-native-firebase/auth";
import { GoogleSignin } from "@react-native-google-signin/google-signin";

// This is the OAuth web client ID generated for the Firebase Android app.
// It is public client configuration, not a secret.
const GOOGLE_WEB_CLIENT_ID = "1019590571254-v9ak211tps2dlstmbiiovh3vtb7jkv7c.apps.googleusercontent.com";

let configured = false;

// Configure once per native process; repeated screen mounts must not reset the client.
export function configureFirebaseAuth(): void {
  if (configured) return;
  GoogleSignin.configure({ webClientId: GOOGLE_WEB_CLIENT_ID, offlineAccess: false });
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
