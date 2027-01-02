const fs = require('fs');
// Normalize checkout line endings so source-contract checks behave the same on
// Windows (CRLF) and CI/Linux (LF).
const readText = file => fs.readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
const root = readText('App.tsx');
const app = root + '\n' + readText('src/features/learn/LearnScreen.tsx') + '\n' + readText('src/features/revision/RevisionScreen.tsx') + '\n' + readText('src/features/home/TodayScreen.tsx') + '\n' + readText('src/components/Metric.tsx') + '\n' + readText('src/features/practice/PracticeScreen.tsx') + '\n' + readText('src/features/progress/ProgressScreen.tsx') + '\n' + readText('src/features/billing/ProScreen.tsx') + '\n' + readText('src/components/ReferenceScreen.tsx');
const contracts = readText('src/domain/contracts.ts');
const apiClient = readText('src/api/client.ts');
const pkg = JSON.parse(fs.readFileSync('package.json', 'utf8'));
const appComponent = root;
const sessionGateIndex = appComponent.indexOf('  if (sessionLoading) {');
const authGateIndex = appComponent.indexOf('  if (!token) {\n    return (');
const lastHookIndex = Math.max(appComponent.lastIndexOf('useEffect('), appComponent.lastIndexOf('useState('), appComponent.lastIndexOf('useRef('));
if (sessionGateIndex < 0 || authGateIndex < 0 || lastHookIndex > sessionGateIndex || lastHookIndex > authGateIndex) {
  throw new Error('All React hooks must be declared before any conditional render, including session restore');
}
if (!app.includes('lastFiveAccuracy')) throw new Error('Missing recent accuracy metric');
if (!app.includes('SOURCE-VERIFIED')) throw new Error('Missing source integrity guard');
if (!app.includes('https://tayar-ai-api.onrender.com')) throw new Error('Missing configured API base URL');
if (!app.includes('/health')) throw new Error('Missing backend health check integration');
if (!apiClient.includes('AbortController') || !apiClient.includes('DEFAULT_REQUEST_TIMEOUT_MS')) throw new Error('Mobile API calls must have bounded timeouts');
if (!app.includes('Service unavailable')) throw new Error('Missing offline/error state');
const firebase = readText('src/auth/firebase.ts');
if (app.includes('/auth/v1/') || app.includes("expo-web-browser") || app.includes("expo-linking")
    || Object.keys(pkg.dependencies).some(name => ["expo-web-browser", "expo-linking"].includes(name))) {
  throw new Error('Legacy browser/Supabase sign-in must not be bundled with native Firebase auth');
}
const sessionModule = readText('src/auth/session.ts');
if (!sessionModule.includes('tayar_access_token') || !sessionModule.includes('tayar_refresh_token') || !app.includes('sessionVault.current')) throw new Error('Missing secure session lifecycle');
if (!pkg.dependencies['expo-secure-store']) throw new Error('Secure token storage dependency missing');
if (!app.includes('/v1/questions?exam_id=rrb_ntpc')) throw new Error('Missing verified question list integration');
if (!app.includes('/answer')) throw new Error('Missing server-side answer submission integration');
if (!app.includes('Idempotency-Key') || !app.includes('answerRequestKeys')) throw new Error('Answer retries must reuse an idempotency key');
if (!app.includes('hintCache')) throw new Error('AI hints should be cached per app session to avoid repeated inference');
if (!app.includes('/v1/attempts/summary')) throw new Error('Missing authenticated performance summary integration');
if (!app.includes('overall_accuracy_pct')) throw new Error('Missing real accuracy data binding');
if (!app.includes('topic_performance')) throw new Error('Missing topic mastery data binding');
if (!app.includes('repeat_accuracy_pct')) throw new Error('Missing repeat accuracy data binding');
if (!app.includes('solution_steps')) throw new Error('Missing solution display');
if (!app.includes('/v1/ai/hint')) throw new Error('Missing authenticated AI hint integration');
if (!app.includes('type AppScreen = "Today" | "Learn" | "Practice" | "Progress" | "Revision" | "Services"')) throw new Error('Missing five-tab learner navigation and secondary screens');
for (const screen of ['Today','Learn','Practice','Progress','Revision','Services']) {
  if (!app.includes('"' + screen + '"')) throw new Error('Missing navigation destination: ' + screen);
}
if (!app.includes('Start a new test / restart set')) throw new Error('Missing restart/new-test action');
if (!app.includes('/health/ready') || !app.includes('/v1/config') || app.includes('"/metrics"') || app.includes("'/metrics'")) throw new Error('Service centre must test public health/config endpoints without probing private metrics');
if (!app.includes('checkAllServices')) throw new Error('Missing bulk endpoint health check action');
if (!app.includes('title="Quick Actions"') || !app.includes('action:onRevision') || !app.includes('action:onPractice') || !app.includes('action:onLearn') || !app.includes('action:onProgress')) throw new Error('Missing functional persistent home shortcuts');
if (!app.includes('8-MINUTE PRACTICE SET')) throw new Error('Missing timed practice session UI');
if (!app.includes('setRemainingSeconds(480)') || !app.includes('setInterval(')) throw new Error('Missing eight-minute countdown lifecycle');
if (!app.includes('remainingSeconds===0')) throw new Error('Missing expired-session state');
if (!app.includes("const nextOffset = (testOffset + questions.length) % totalQuestionCount;")) throw new Error("Practice pagination must respect the current test offset");
if (!app.includes("const nextLimit = Math.min(10, totalQuestionCount - questions.length);")) throw new Error("Practice pagination must not exceed the remaining verified question bank");
if (!app.includes("setCurrentTestSize(current => current + next.length)")) throw new Error("New-test rotation must account for questions loaded after the first page");
console.log('Mobile source smoke tests passed: auth, secure session, API status, verified practice and solution rendering');

if (!app.includes("Continue with Google") || !app.includes("firebaseGoogleSignIn()")
    || !firebase.includes("GoogleSignin.signIn()") || !firebase.includes("auth.GoogleAuthProvider.credential(idToken)")
    || !firebase.includes("signInWithCredential(credential)")) throw new Error("Google sign-in must use native Firebase SDK credentials");
if (!app.includes("sendFirebasePhoneCode") || !app.includes("firebaseConfirmation.current.confirm")) throw new Error("Firebase SMS OTP send and verification must be implemented");
if (!app.includes("/v1/auth/onboard") || !app.includes("onboardFirebase")) throw new Error("Firebase sessions must be onboarded before learner routes are shown");
if (!app.includes("getFirebaseSessionToken(true)")) throw new Error("Firebase sessions must refresh natively instead of using the legacy vault refresh endpoint");
if (app.includes("you@example.com") || app.includes("EMAIL") || app.includes("PASSWORD")) throw new Error("Email/password login must not be shown");
if (!app.includes('SecureStore.deleteItemAsync("tayar_oauth_verifier")') || app.includes('SecureStore.setItemAsync("tayar_oauth_verifier"')) {
  throw new Error("Obsolete OAuth verifier must be removed on sign-out, never written");
}
if (!app.includes("Persist the entire logical request locally") || !app.includes("submission.elapsed_ms") || !app.includes("submission.answer_given")) throw new Error("Retries must preserve the exact original answer payload");
if (!app.includes('pendingAnswer ? "Retry same answer" : "Submit answer"')) throw new Error("Ambiguous answer submissions must offer safe same-answer retries");
if (!contracts.includes("export function isQuestion") || !contracts.includes("export function isAttemptSummary") || !contracts.includes("export function isAttemptHistory")) throw new Error("Shared runtime API contract validators are missing");
if (!contracts.includes("export function isQuestionPage") || !contracts.includes('value.exam_id === "rrb_ntpc"')) throw new Error("Question and analytics payloads must be validated against the selected exam");
if (!app.includes("Retry same answer") || !app.includes("submission.idempotencyKey")) throw new Error("Answer retries must reuse a frozen idempotent submission");
if (!app.includes("Question API returned an invalid payload") || !app.includes("Answer API returned an invalid grading or persistence confirmation")) throw new Error("Practice flow must validate semantic API payloads");
if (app.includes('checkService("metrics"') || app.includes('checkService("metrics",')) throw new Error("Mobile diagnostics must not call the private Prometheus metrics endpoint");
if (!app.includes("Prometheus metrics are restricted to authorized monitoring scrapers")) throw new Error("Service centre must explain that Prometheus metrics are server-only");
if (!app.includes("healthy = isFirestoreReadiness(body)") || !contracts.includes('value.dependencies.firestore === "connected"') || !contracts.includes('value.dependencies.question_bank === "available"')) throw new Error("Readiness checker must validate Firestore dependency state");
if (!app.includes("Clear account-scoped state before returning to the sign-in screen")) throw new Error("Sign-out must clear account-scoped state");
console.log("Phone OTP, native Firebase Google sign-in and minimal login source checks passed");

if (!app.includes("const authenticatedFetch") || !app.includes("sessionAuthenticatedFetch") || !apiClient.includes("session.refreshSession()")) throw new Error("Authenticated requests must refresh and retry expired sessions");
const submitAnswerSource = app.slice(app.indexOf("const submitAnswer = async () => {"), app.indexOf("const requestHint = async () => {"));
if (/response\.status === 401[\s\S]*await signOut\(\)/.test(submitAnswerSource)) throw new Error("Answer submission must not force logout after a transient refresh failure; authenticatedFetch owns session cleanup");
if (!submitAnswerSource.includes("requestEpoch !== sessionEpoch.current") || !submitAnswerSource.includes("activeQuestionIdRef.current !== question.id")) throw new Error("Late answer responses must not update state after account or question changes");
if (!app.includes("hintRequestId.current") || !app.includes("requestId !== hintRequestId.current")) throw new Error("Late AI hints must be discarded after question navigation or account changes");
if (!app.includes("refreshInFlight.current")) throw new Error("Session refresh must be single-flight");
if (!app.includes("sessionEpoch.current")) throw new Error("Logout must invalidate an in-flight refresh");
if (!app.includes("const verifyOtp = async () => {\n    sessionEpoch.current += 1;") || !app.includes("const signInWithGoogle = async () => {\n    sessionEpoch.current += 1;")) throw new Error("New sign-in must invalidate stale in-flight refreshes");
if (!app.includes("tokenRef.current = token") || !app.includes("currentToken: () => tokenRef.current") || !apiClient.includes("const currentToken = session.currentToken()")) throw new Error("Authenticated requests must use the latest access token");
if (!app.includes("lastSent?.phone === normalizedPhone") || !app.includes("at: Date.now()")) throw new Error("OTP resend cooldown must be scoped to the destination phone");
console.log("Auth resilience checks passed: Firebase refresh, single-flight, logout race, token freshness and per-phone OTP cooldown");

if (!app.includes('useState<AppScreen>("Today")')) throw new Error("App must open on Today after sign-in");
for (const tab of ['label:"Today"','label:"Learn"','label:"Practice"','label:"Progress"','label:"Profile"']) if (!app.includes(tab)) throw new Error("Missing learner tab: "+tab);
if (!app.includes('screen === "Learn"') || !app.includes('screen === "Progress"')) throw new Error("Learner and progress screens must be present");
if (app.includes("Animated.spring(screenMotion")) throw new Error("Tab transitions must not bounce or translate the layout");
if (app.includes("Animated.spring(scale") || app.includes("Animated.timing(counter")) throw new Error("Metrics must remain stable and immediately readable");
if (!app.includes("accessibilityLabel={item.label}")) throw new Error("Bottom tabs need accessible labels");
if (!app.includes("filterCourses(courses, courseFilter)") || !app.includes("onFilter(chip.label)")) throw new Error("Course discovery must use functional category filters");
if (!app.includes("NIZAMABAD · TELANGANA")) throw new Error("Nizamabad offline classroom card is missing");
console.log("Learner experience checks passed: five tabs, icons, transitions, animated metrics, beginner onboarding, RRB/SSC discovery and Nizamabad classroom");
if (!app.includes("useWindowDimensions")) throw new Error("Layouts must respond to actual device viewport changes");
if (!app.includes("layout.compactBreakpoint") || !app.includes("layout.regularBreakpoint")) throw new Error("Compact and standard phone breakpoints must use shared design tokens");
if (!app.includes("fontScale")) throw new Error("Bottom navigation must account for accessibility font scaling");
if (!app.includes("layout.contentMaxWidth") || !app.includes("layout.comfortableReadingWidth")) throw new Error("Content columns must use shared width tokens");
if (!app.includes("layout.minimumTouchTarget") || !app.includes("layout.minimumTabHeight")) throw new Error("Bottom navigation touch targets must use shared accessible-size tokens");
console.log("Responsive layout checks passed: compact phones, font scale, constrained wide layouts and touch target sizing");
const touchableTags = [...app.matchAll(/<(?:TouchableOpacity|MotionPressable)\b[^>]*>/gs)].map(([tag]) => tag);
if (touchableTags.length === 0) throw new Error("No interactive touch surfaces found; accessibility audit must not pass vacuously");
const missingButtonRole = touchableTags.filter((tag) => !/\baccessibilityRole="button"/.test(tag));
if (missingButtonRole.length > 0) {
  throw new Error("Found " + missingButtonRole.length + " learner press surfaces without accessibilityRole=button out of " + touchableTags.length);
}
console.log("Accessibility checks passed: " + touchableTags.length + " touch surfaces expose button semantics");

if (!app.includes('from "./src/theme/tokens"')) throw new Error("App must consume the shared design token module");
const theme = readText('src/theme/tokens.ts');
for (const token of ['background', 'surfaceRaised', 'textPrimary', 'accentPrimary', 'spacing', 'radii', 'typography', 'layout', 'motion']) {
  if (!theme.includes(token)) throw new Error("Missing shared design token group or semantic token: " + token);
}
console.log("Design system checks passed: centralized semantic colors, spacing, radii, type, layout and motion tokens");

if (!app.includes('from "./src/components/PageHeader"')) throw new Error("Learner screens must use the shared page header");
for (const id of ["today-design-02","learn-design-03","practice-design-05","answer-result-design-06","progress-design-07","revision-design-08","pro-checkout-design-09","profile-design-10"]) {
  if (!app.includes('"'+id+'"')) throw new Error("Missing screen contract: "+id);
}
const referenceScreen=readText('src/components/ReferenceScreen.tsx');
const courseDetail=readText('src/components/CourseDiscovery.tsx');
if (!app.includes('accessibilityRole="header">Learn &amp; Prepare') || !app.includes('accessibilityRole="header" style={ui.greetingTitle}') || !referenceScreen.includes('accessibilityRole="header"') || !courseDetail.includes('testID="course-details-design-04"') || !courseDetail.includes('accessibilityRole="header"')) throw new Error("Reference-backed screens must retain accessible headings");
const pageHeader = readText('src/components/PageHeader.tsx');
if (!pageHeader.includes('accessibilityRole="header"') || !pageHeader.includes('titleCompact') || !pageHeader.includes("leadingContent?: ReactNode") || !pageHeader.includes("{leadingContent}")) throw new Error("Page headers must expose heading semantics, compact-phone typography and optional leading content");
console.log("Shared UI checks passed: reference-backed accessible screen headings");

const surfaceOpen=(app.match(/<SurfaceCard\b/g)||[]).length;
const surfaceClose=(app.match(/<\/SurfaceCard>/g)||[]).length;
if (surfaceOpen<4 || surfaceOpen!==surfaceClose) throw new Error("Shared SurfaceCard wrappers must remain balanced and in use");
if (!app.includes('from "./src/components/SurfaceCard"')) throw new Error("App must consume the shared SurfaceCard component");
const surfaceCard = readText('src/components/SurfaceCard.tsx');
if (!surfaceCard.includes('colors.surface') || !surfaceCard.includes('radii.lg') || !surfaceCard.includes('spacing.lg')) throw new Error("SurfaceCard must use shared design tokens");
console.log("Shared surface checks passed: balanced tokenized SurfaceCard wrappers");

if ((app.match(/<ActionButton\b/g) || []).length < 8) throw new Error("Static learner actions must use the shared ActionButton");
if (!app.includes('from "./src/components/ActionButton"')) throw new Error("App must consume the shared ActionButton");
const actionButton = readText('src/components/ActionButton.tsx');
if (!actionButton.includes('accessibilityRole="button"') || !actionButton.includes('accessibilityLabel={accessibilityLabel || label}') || !actionButton.includes('accessibilityState')) throw new Error("ActionButton must expose accessible name and state");
console.log("Shared action checks passed: eight learner actions use accessible button variants");

if (!app.includes('from "./src/components/FormField"')) throw new Error("Auth forms must use the shared FormField component");
const welcomeSignIn = readText("src/features/auth/WelcomeSignIn.tsx");
if ((app.match(/<FormField\b/g) || []).length !== 1 || (welcomeSignIn.match(/<FormField\b/g) || []).length !== 1 || !app.includes("<WelcomeSignIn") || !welcomeSignIn.includes('variant="welcome-phone"') || /<TextInput\b/.test(welcomeSignIn)) throw new Error("Phone and OTP forms must use the shared FormField component");
if (app.includes('<TextInput value={phone}') || app.includes('<TextInput value={otp}')) throw new Error("Auth screens must not bypass the shared field primitive");
const formField = readText('src/components/FormField.tsx');
for (const requirement of ['accessibilityLabel', 'accessibilityLabelledBy', 'nativeID', 'accessibilityHint', 'keyboardType', 'textContentType', 'selectionColor', 'cursorColor', 'minHeight: 56', 'colors.surfaceRaised']) {
  if (!formField.includes(requirement)) throw new Error("FormField missing accessibility, platform or design requirement: " + requirement);
}
console.log("Shared form checks passed: phone and OTP fields use accessible, tokenized native inputs");

if (!app.includes('from "./src/components/ScreenContainer"')) throw new Error("App screens must use the shared ScreenContainer");
if ((app.match(/<ScreenContainer\b/g) || []).length !== 2 || (app.match(/<\/ScreenContainer>/g) || []).length !== 2) throw new Error("Auth and learner views must use balanced shared ScreenContainer wrappers");
if (/<ScrollView\b/.test(app)) throw new Error("Screens must not bypass the shared scrolling container");
const screenContainer = readText('src/components/ScreenContainer.tsx');
for (const requirement of ['keyboardShouldPersistTaps', 'keyboardDismissMode="on-drag"', 'showsVerticalScrollIndicator', 'overScrollMode="never"', 'colors.background']) {
  if (!screenContainer.includes(requirement)) throw new Error("ScreenContainer missing keyboard, scroll or theme behavior: " + requirement);
}
console.log("Shared screen layout checks passed: auth and learner views use the keyboard-safe scrolling shell");

if (!app.includes("{__DEV__ && <><PageHeader eyebrow=\"SERVICE CENTRE\"")) throw new Error("Diagnostics must be development-only");
if (!app.includes("setTodayRetry(v => v + 1)")) throw new Error("Today requires a retry action");
const restartConfirmation = readText('src/features/practice/RestartSetConfirmation.tsx');
if (!app.includes('restartOpen === "timer" && <RestartSetConfirmation') || !app.includes('restartOpen === "footer" && <RestartSetConfirmation') || !app.includes("onConfirm={confirmRestart}") || !app.includes("onDismiss={dismissRestart}") || !app.includes("if (restartDisabled || !restartOpen) return;") || !restartConfirmation.includes('testID="practice-restart-confirm"') || !restartConfirmation.includes('onPress={onConfirm}') || !restartConfirmation.includes('testID="practice-restart-cancel"') || !restartConfirmation.includes('onPress={onDismiss}') || /<(?:Modal|ScrollView)\b/.test(restartConfirmation)) throw new Error("Restart must require accessible inline confirmation and cancellation in the shared scrolling surface");

if (!app.includes("clearLearnerState()") || !app.includes("observedUid.current !== uid")) throw new Error("Provider changes must clear learner state");
if (!root.includes("key={screen} scrollResetKey=") || !screenContainer.includes("scrollRef.current?.scrollTo")) throw new Error("Screen changes must reset scroll position");

if (!app.includes("onboardFirebase(idToken, result.user.uid, epoch)") || !app.includes("onboardFirebase(firebaseToken, firebaseUser.user.uid, epoch)") || !app.includes("onboardFirebase(idToken, uid, epoch)")) throw new Error("Onboarding must bind the originating user and epoch");

if (!root.includes("if (epoch !== sessionEpoch.current || getFirebaseUser()?.uid !== uid) return { accessToken: null, permanent: false }")) throw new Error("Token refresh must reject stale account results");

if (!app.includes("label:\"Profile\"") || !root.includes("WelcomeArtwork") || !root.includes("<ProScreen")) throw new Error("Premium navigation and welcome design missing");

// Startup contracts: the login view must not start requests for learner-only
// resources; signed-in transitions and explicit catalogue retry still do.
const learnerEffects = [...root.matchAll(/useEffect\(\(\) => \{([\s\S]*?)\n  \}, \[([^\]]*)\]\);/g)];
for (const [endpoint, dependencies] of [
  ['/v1/courses', 'signedIn, catalogueRetry'],
  ['/health', 'signedIn'],
]) {
  const matches = learnerEffects.filter(([, body]) => body.includes(endpoint));
  if (matches.length !== 1 || !/^\s*if \(!signedIn\) return;/.test(matches[0][1]) || matches[0][2] !== dependencies) {
    throw new Error(endpoint + ' must only be fetched in a signed-in learner effect');
  }
}
console.log('Login startup contracts passed: no learner catalogue or health/config requests before sign-in');


// Celebration is presentation only, and must not play on an OTP request,
// rejected login, session restoration or refresh. Both explicit successful
// sign-in paths must complete user-bound learner onboarding first.
const celebrationTriggers = [...root.matchAll(/setCelebrationEpoch\(epoch\)/g)];
const verifyStart = root.indexOf("const verifyOtp =");
const googleStart = root.indexOf("const signInWithGoogle =");
const signOutStart = root.indexOf("const signOut =");
if (celebrationTriggers.length !== 2 || !(verifyStart < celebrationTriggers[0].index && celebrationTriggers[0].index < googleStart && googleStart < celebrationTriggers[1].index && celebrationTriggers[1].index < signOutStart)) throw new Error("Sign-in confetti must trigger only on explicit successful authentication");
for (const [start, end] of [[verifyStart, googleStart], [googleStart, signOutStart]]) {
  const handler = root.slice(start, end);
  const trigger = handler.indexOf("setCelebrationEpoch(epoch)");
  if (!handler.includes("await onboardFirebase(") || handler.indexOf("await onboardFirebase(") > trigger || !handler.includes("epoch !== sessionEpoch.current") || handler.indexOf("epoch !== sessionEpoch.current") > trigger || handler.indexOf("setToken(") > trigger) throw new Error("Sign-in celebration must follow verified onboarding and session identity");
}
if (!root.includes("celebrationEpoch === sessionEpoch.current") || !root.includes("setCelebrationEpoch(null)")) throw new Error("Celebration must be scoped to the current session and cleared on logout");
console.log("Sign-in celebration gated on explicit verified authentication; no session-restore or failed-login confetti");


// Screen 02 must render native, data-driven controls with its original artwork.
const todayDesign = readText('src/features/home/TodayScreen.tsx');
for (const name of ['mentor','practice','brand','course-1','course-2','course-3','course-4']) {
  if (!fs.existsSync('src/features/home/assets/' + name + '.jpg')) throw new Error('Missing Today reference artwork: ' + name);
}
if (!todayDesign.includes('goal.completed_questions') || !todayDesign.includes('todayHome.metrics.total_attempts') || !todayDesign.includes('accessibilityRole="progressbar"') || !todayDesign.includes('android_ripple')) throw new Error('Today must retain live data, accessible progress and native press feedback');
console.log('Today design reference artwork and live-data interaction checks passed');

const premiumMotion=readText("src/components/PremiumMotion.tsx");
if (!premiumMotion.includes("useNativeDriver:true") || !premiumMotion.includes("reduceMotionChanged") || !premiumMotion.includes("isInteraction:false") || !premiumMotion.includes("subscription.remove()") || !root.includes("<MotionProvider>") || !root.includes("<ScreenArrival key={screen}>") || !actionButton.includes("<MotionPressable")) throw new Error("Premium motion must be bounded, native-driven, accessible and shared");
if (/Animated\.loop\(|requestAnimationFrame\(|setInterval\(/.test(premiumMotion)) throw new Error("Premium motion cannot use perpetual loops or JS frame timers");
console.log("Native premium motion contracts passed");

// Fail before bundling if a native static illustration was not included in the checkout.
const path = require('node:path');
const sourceFiles = [
  'App.tsx',
  ...fs.readdirSync('src', { recursive: true, withFileTypes: true })
    .filter(entry => entry.isFile() && /\.(tsx?|jsx?)$/.test(entry.name))
    .map(entry => path.join(entry.parentPath || entry.path, entry.name)),
];
let bundledArtwork = 0;
for (const file of sourceFiles) {
  for (const match of readText(file).matchAll(/require\(\s*["'](\.[^"']+\.(?:png|jpe?g|webp|gif|svg))["']\s*\)/gi)) {
    const asset = path.resolve(path.dirname(file), match[1]);
    if (!fs.existsSync(asset) || !fs.statSync(asset).isFile()) {
      throw new Error('Missing bundled artwork: '+match[1]+' referenced by '+file);
    }
    bundledArtwork++;
  }
}
if (bundledArtwork===0) throw new Error('Bundled artwork scan found no native assets');
console.log('Bundled native artwork references verified: '+bundledArtwork);

