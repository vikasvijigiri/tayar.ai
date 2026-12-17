// ruleid: tayar-js-hardcoded-secret
const apiKey = "fake-example-key-123456";
// ok: tayar-js-hardcoded-secret
const apiKey = process.env.API_KEY;

// ruleid: tayar-js-sensitive-log
console.log(accessToken);
// ok: tayar-js-sensitive-log
console.log("Request completed");

// ruleid: tayar-js-token-storage
AsyncStorage.setItem("access_token", token);
// ok: tayar-js-token-storage
SecureStore.setItemAsync("access_token", token);

// ruleid: tayar-js-unchecked-json, tayar-js-raw-fetch
fetch(url).then(r => r.json());
// ok: tayar-js-unchecked-json
// ruleid: tayar-js-raw-fetch
fetch(url).then(r => { if (!r.ok) throw new Error("Failed"); return r.json(); });

// ruleid: tayar-js-raw-fetch
fetch(url);
// ok: tayar-js-raw-fetch
apiFetch(url);

// ruleid: tayar-js-weak-crypto
const token = Math.random();
// ok: tayar-js-weak-crypto
const token = Crypto.randomUUID();

// ruleid: tayar-js-untrusted-html
element.innerHTML = input;
// ok: tayar-js-untrusted-html
element.textContent = input;

// ruleid: tayar-js-webview-origin
const view = <WebView originWhitelist={["*"]} />;
// ok: tayar-js-webview-origin
const view = <WebView originWhitelist={["https://example.invalid"]} />;

// ruleid: tayar-js-empty-catch
try { run(); } catch (err) {}
// ok: tayar-js-empty-catch
try { run(); } catch (err) { report(err); }

// ruleid: tayar-js-debugger
debugger;
// ok: tayar-js-debugger
console.info("Ready");

// ruleid: tayar-js-auth-bypass
const headers = { Authorization: "Bearer fake-token-123456" };
// ok: tayar-js-auth-bypass
const headers = { Authorization: "Bearer " + token };

// ruleid: tayar-js-frontend-boundary
import auth from '@react-native-firebase/auth';
// ok: tayar-js-frontend-boundary
import { getFirebaseUser } from './auth/firebase';
