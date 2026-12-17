import React, { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  Alert,
  BackHandler,
  FlatList,
  Image,
  KeyboardAvoidingView,
  Platform,
  SafeAreaView,
  ScrollView,
  StatusBar,
  Text,
  TouchableOpacity,
  View,
  useWindowDimensions,
} from "react-native";
import * as SecureStore from "expo-secure-store";
import * as Linking from "expo-linking";
import * as WebBrowser from "expo-web-browser";
import * as Crypto from "expo-crypto";
import type { FirebaseAuthTypes } from "@react-native-firebase/auth";
import { SessionVault, oauthCode } from "./src/auth/session";
import { firebaseAuthErrorMessage, getFirebaseSessionToken, getFirebaseUser, sendFirebasePhoneCode, signInWithGoogle as firebaseGoogleSignIn, signOutFirebase, subscribeToFirebaseUser } from "./src/auth/firebase";
import { apiFetch, DEFAULT_REQUEST_TIMEOUT_MS } from "./src/api/client";
import { C, layout } from "./src/theme/tokens";
import { s } from "./src/theme/appStyles";
import { LearnScreen } from "./src/features/learn/LearnScreen";
import { RevisionScreen } from "./src/features/revision/RevisionScreen";
import { optionAnswerKey } from "./src/domain/learnerInteractions";
import { PageHeader } from "./src/components/PageHeader";
import { SurfaceCard } from "./src/components/SurfaceCard";
import { ActionButton } from "./src/components/ActionButton";
import { FormField } from "./src/components/FormField";
import { ScreenContainer } from "./src/components/ScreenContainer";
import { SavedPractice } from "./src/components/SavedPractice";
import { AccountLifecycle } from "./src/components/AccountLifecycle";
import { SafeAreaProvider, useSafeAreaInsets } from "react-native-safe-area-context";

const API_BASE_URL = (process.env.EXPO_PUBLIC_API_BASE_URL || "https://tayar-ai-api.onrender.com").replace(/\/+$/, "");
// This key is an idempotency identifier, not an authentication secret.
function createIdempotencyKey(): string {
  return Crypto.randomUUID();
}

type ApiStatus = "checking" | "online" | "offline";
type AppScreen = "Today" | "Learn" | "Practice" | "Progress" | "Revision" | "Services";
type ServiceCheck = { status: "checking" | "online" | "attention"; detail: string };
import {
  isAnswerFeedback,
  isAttemptHistory,
  isAttemptSummary,
  isQuestion,
  isQuestionPage,
  isTodayHome,
  isCourseCatalog,
  isRecord,
  type AnswerFeedback,
  type AttemptHistoryItem,
  type AttemptSummary,
  type Question,
  type QuestionPage,
  type TopicPerformance,
  type TodayHome,
  type Course,
} from "./src/domain/contracts";

function AppContent() {
  const { width: viewportWidth, fontScale } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const compactWidth = viewportWidth < layout.compactBreakpoint;
  const pageGutter = viewportWidth < 360 ? 16 : viewportWidth < layout.regularBreakpoint ? 20 : 24;
  const contentMaxWidth = Math.min(viewportWidth, layout.contentMaxWidth);
  // React Native's SafeAreaView handles iOS safe areas, but Android edge-to-edge
  // builds still need an explicit status-bar inset for content placed at the top.
  const statusBarInset = Platform.OS === "android" ? (StatusBar.currentHeight ?? 24) : 0;
  const pageTopInset = Math.max(18, statusBarInset + 8);
  const [screen, setScreen] = useState<AppScreen>("Today");
  const [courseFilter, setCourseFilter] = useState("All");
  const [todayRetry, setTodayRetry] = useState(0);
  const [serviceChecks, setServiceChecks] = useState<Record<string, ServiceCheck>>({});
  const [serviceCheckLoading, setServiceCheckLoading] = useState(false);
  const [apiStatus, setApiStatus] = useState<ApiStatus>("checking");
  const [learnerServicesEnabled, setLearnerServicesEnabled] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const tokenRef = useRef<string | null>(null);
  tokenRef.current = token;
  const refreshInFlight = useRef<Promise<{ accessToken: string | null; permanent: boolean }> | null>(null);
  const firebaseOnboardedUid = useRef<string | null>(null);
  const sessionEpoch = useRef(0);
  const sessionVault = useRef(new SessionVault(SecureStore));
  const [sessionLoading, setSessionLoading] = useState(true);
  const [phone, setPhone] = useState("+91 ");
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const firebaseConfirmation = useRef<FirebaseAuthTypes.ConfirmationResult | null>(null);
  const otpLastSentAt = useRef<{ phone: string; at: number } | null>(null);
  const [authLoading, setAuthLoading] = useState(false);
  const [authMessage, setAuthMessage] = useState("");
  const [authError, setAuthError] = useState(false);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [totalQuestionCount, setTotalQuestionCount] = useState(0);
  const [testOffset, setTestOffset] = useState(0);
  const [currentTestSize, setCurrentTestSize] = useState(0);
  const [questionLoading, setQuestionLoading] = useState(false);
  const [questionError, setQuestionError] = useState("");
  const [selectedAnswer, setSelectedAnswer] = useState("");
  const [answerLoading, setAnswerLoading] = useState(false);
  const [feedback, setFeedback] = useState<AnswerFeedback | null>(null);
  const [hint, setHint] = useState("");
  const [hintLoading, setHintLoading] = useState(false);
  const [summary, setSummary] = useState<AttemptSummary | null>(null);
  const [todayHome, setTodayHome] = useState<TodayHome | null>(null);
  const [todayLoading, setTodayLoading] = useState(false);
  const [todayError, setTodayError] = useState("");
  const [courses, setCourses] = useState<Course[]>([]);
  const [attemptHistory, setAttemptHistory] = useState<AttemptHistoryItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [remainingSeconds, setRemainingSeconds] = useState(480);
  const [questionStrategy, setQuestionStrategy] = useState<"baseline" | "mixed_baseline" | "weak_topic_focus">("baseline");
  const [focusTopic, setFocusTopic] = useState<{ slug: string; topic: string; attempts: number; accuracy_pct: number } | null>(null);
  const questionStartedAt = useRef(Date.now());
  const sessionDeadline = useRef<number | null>(null);
  const answerRequestKeys = useRef<Map<string, { idempotencyKey: string; answer_given: string; elapsed_ms: number }>>(new Map());
  // Keep hint results for this app session to avoid repeated paid inference for the same question.
  const hintCache = useRef<Map<string, string>>(new Map());
  const hintRequestId = useRef(0);
  const activeQuestionIdRef = useRef<string | null>(null);
  activeQuestionIdRef.current = questions[questionIndex]?.id ?? null;

  // Firebase persists its native session independently of SecureStore. On
  // relaunch, reconnect it to the stable learner identity before showing data.
  useEffect(() => {
    let active = true;
    apiFetch(API_BASE_URL + "/v1/courses").then(async response => {
      const data: unknown = await response.json().catch(() => null);
      if (response.ok && isCourseCatalog(data) && active) setCourses(data.courses);
    }).catch(() => undefined);
    return () => { active = false; };
  }, []);

  useEffect(() => {
    let active = true;
    const sync = async (user: FirebaseAuthTypes.User | null) => {
      if (!user) {
        // A provider sign-out can happen outside this component (for example
        // after account disablement). Never leave the previous learner bearer
        // active while the native Firebase session is empty.
        if (active && getFirebaseUser() === null) {
          sessionEpoch.current += 1;
          refreshInFlight.current = null;
          firebaseOnboardedUid.current = null;
          tokenRef.current = null;
          setToken(null);
          setSessionLoading(false);
        }
        return;
      }
      const uid = user.uid;
      try {
        const idToken = await user.getIdToken(false);
        if (!idToken || !active || getFirebaseUser()?.uid !== uid) return;
        if (firebaseOnboardedUid.current !== uid) await onboardFirebase(idToken);
        // Do not let a slow onboarding request for an old account install its
        // token after the user has switched accounts.
        if (active && getFirebaseUser()?.uid === uid) {
          tokenRef.current = idToken; setToken(idToken); setSessionLoading(false);
        }
      } catch {
        if (active && getFirebaseUser()?.uid === uid) { setToken(null); setSessionLoading(false); setAuthError(true); setAuthMessage("Sign-in could not be connected to your learner profile."); }
      }
    };
    const unsubscribe = subscribeToFirebaseUser(user => { void sync(user); });
    const existing = getFirebaseUser();
    if (existing) void sync(existing);
    return () => { active = false; unsubscribe(); };
  }, []);

  useEffect(() => {
    let active = true;
    const check = async () => {
      try {
        const response = await apiFetch(`${API_BASE_URL}/health`);
        if (!response.ok) throw new Error("API health check failed");
        const data = await response.json();
        if (data.status !== "ok" || data.service !== "tayar-ai-api" || typeof data.version !== "string" || data.version.length === 0) throw new Error("Unexpected health response");
        if (active) setApiStatus("online");
        const configResponse = await apiFetch(`${API_BASE_URL}/v1/config`);
        if (configResponse.ok) {
          const cfg = await configResponse.json();
          if (active) setLearnerServicesEnabled(cfg?.learner_services_enabled === true);
        }
      } catch {
        if (active) setApiStatus("offline");
      }
    };
    check();
    return () => { active = false; };
  }, []);


  const onboardFirebase = async (idToken: string) => {
    const response = await apiFetch(API_BASE_URL + "/v1/auth/onboard", {
      method: "POST",
      headers: { Authorization: "Bearer " + idToken, "Content-Type": "application/json" },
      body: "{}",
    }, 15000);
    if (!response.ok) throw new Error("Could not create your learner profile.");
    const data = await response.json().catch(() => ({}));
    if (typeof data.learner_id !== "string") throw new Error("Learner profile response was invalid.");
    firebaseOnboardedUid.current = getFirebaseUser()?.uid ?? null;
  };

  const sendOtp = async () => {
    setAuthMessage(""); setAuthError(false);
    const phoneDigits = phone.replace(/\D/g, "");
    const nationalNumber = phoneDigits.startsWith("91") ? phoneDigits.slice(2) : phoneDigits;
    const normalizedPhone = `+91${nationalNumber}`;
    if (!/^[6-9]\d{9}$/.test(nationalNumber)) { setAuthError(true); setAuthMessage("Enter your 10-digit Indian mobile number."); return; }
    const lastSent = otpLastSentAt.current;
    const waitMs = lastSent?.phone === normalizedPhone ? 30000 - (Date.now() - lastSent.at) : 0;
    if (waitMs > 0) { setAuthError(true); setAuthMessage("Wait " + Math.ceil(waitMs / 1000) + "s before requesting another code."); return; }
    setAuthLoading(true);
    try { firebaseConfirmation.current = await sendFirebasePhoneCode(normalizedPhone); otpLastSentAt.current = { phone: normalizedPhone, at: Date.now() }; setPhone(normalizedPhone); setOtpSent(true); setAuthMessage("Code sent by Firebase."); }
    catch (error) { setAuthError(true); setAuthMessage(firebaseAuthErrorMessage(error, "Could not send code.")); }
    finally { setAuthLoading(false); }
  };

  const verifyOtp = async () => {
    sessionEpoch.current += 1;
    const epoch = sessionEpoch.current;
    refreshInFlight.current = null;
    setAuthMessage(""); setAuthError(false);
    const normalizedOtp = otp.trim();
    if (!/^\d{4,10}$/.test(normalizedOtp)) { setAuthError(true); setAuthMessage("Enter the SMS code."); return; }
    setAuthLoading(true);
    try { if (!firebaseConfirmation.current) throw new Error("Request a new code first."); const result = await firebaseConfirmation.current.confirm(normalizedOtp); if (!result) throw new Error("Firebase did not return a signed-in user."); const idToken = await result.user.getIdToken(true); await onboardFirebase(idToken); if (epoch !== sessionEpoch.current || getFirebaseUser()?.uid !== result.user.uid) return; setToken(idToken); tokenRef.current = idToken; setAuthMessage("Signed in with Firebase."); setAuthError(false); setOtp(""); firebaseConfirmation.current = null; }
    catch (error) { setAuthError(true); setAuthMessage(firebaseAuthErrorMessage(error, "Code verification failed.")); }
    finally { setAuthLoading(false); }
  };

  const signInWithGoogle = async () => {
    sessionEpoch.current += 1;
    const epoch = sessionEpoch.current;
    refreshInFlight.current = null;
    setAuthMessage(""); setAuthError(false); setAuthLoading(true);
    try {
      const firebaseUser = await firebaseGoogleSignIn();
      const firebaseToken = await firebaseUser.user.getIdToken(true);
      await onboardFirebase(firebaseToken); if (epoch !== sessionEpoch.current || getFirebaseUser()?.uid !== firebaseUser.user.uid) return; setToken(firebaseToken); tokenRef.current = firebaseToken; setAuthMessage("Signed in with Google."); setAuthError(false); return;
      /* Legacy Supabase OAuth fallback retained below until Firebase rollout is enabled. */
      /*
      const cfg = await authConfig();
      const redirectTo = Linking.createURL("auth/callback");
      const random = await Crypto.getRandomBytesAsync(32);
      const verifier = Array.from(random, (byte) => byte.toString(16).padStart(2, "0")).join("");
      const digestHex = await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, verifier);
      const digestBytes = (digestHex.match(/.{2}/g) || []).map((part) => parseInt(part, 16));
      const challenge = btoa(String.fromCharCode(...digestBytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
      await SecureStore.setItemAsync("tayar_oauth_verifier", verifier);
      const authorize = cfg.url + "/auth/v1/authorize?provider=google&redirect_to=" + encodeURIComponent(redirectTo) + "&code_challenge=" + challenge + "&code_challenge_method=s256";
      const result = await WebBrowser.openAuthSessionAsync(authorize, redirectTo);
      if (result.type === "cancel" || result.type === "dismiss") { await SecureStore.deleteItemAsync("tayar_oauth_verifier"); return; }
      if (result.type !== "success") throw new Error("Google sign-in was interrupted.");
      const code = oauthCode(result.url, redirectTo);
      const savedVerifier = await SecureStore.getItemAsync("tayar_oauth_verifier");
      await SecureStore.deleteItemAsync("tayar_oauth_verifier");
      if (!savedVerifier) throw new Error("Sign-in expired. Try again.");
      await persistSession(await authRequest("token?grant_type=pkce", { auth_code: code, code_verifier: savedVerifier }), epoch);
      */
    } catch (error) { await SecureStore.deleteItemAsync("tayar_oauth_verifier"); setAuthError(true); setAuthMessage(firebaseAuthErrorMessage(error, "Google sign-in failed.")); }
    finally { setAuthLoading(false); }
  };

  const signOut = async () => {
    sessionEpoch.current += 1;
    const epoch = sessionEpoch.current;
    refreshInFlight.current = null;
    tokenRef.current = null;
    // Queue cleanup immediately, before any provider I/O or a new sign-in.
    const cleanupPending = Promise.allSettled([
      signOutFirebase().catch(() => undefined),
      sessionVault.current.clear(),
      SecureStore.deleteItemAsync("tayar_oauth_verifier"),
    ]);
    // Clear account-scoped state before returning to the sign-in screen.
    setQuestions([]);
    setQuestionIndex(0);
    setTotalQuestionCount(0);
    setTestOffset(0);
    setCurrentTestSize(0);
    setSelectedAnswer("");
    setFeedback(null);
    setHint("");
    setSummary(null);
    setTodayHome(null);
    setTodayError("");
    setScreen("Today");
    setAttemptHistory([]);
    setFocusTopic(null);
    setQuestionStrategy("baseline");
    setQuestionError("");
    setServiceChecks({});
    answerRequestKeys.current.clear();
    hintCache.current.clear();
    sessionDeadline.current = null;
    setRemainingSeconds(480);
    hintRequestId.current += 1;
    setAnswerLoading(false);
    setHintLoading(false);
    setQuestionLoading(false);
    setToken(null);
    const cleanup = await cleanupPending;
    if (epoch !== sessionEpoch.current) return;
    setAuthError(cleanup.some((result) => result.status === "rejected"));
    setAuthMessage(cleanup.some((result) => result.status === "rejected")
      ? "Signed out in this session, but secure storage cleanup failed. Restart the app before switching accounts."
      : "");
  };

  const refreshSession = async (): Promise<{ accessToken: string | null; permanent: boolean }> => {
    if (refreshInFlight.current) return refreshInFlight.current;
    const epoch = sessionEpoch.current;
    const pending = (async () => {
      const firebaseToken = await getFirebaseSessionToken(true).catch(() => null);
      if (firebaseToken) {
        // Keep the in-memory bearer synchronized with Firebase's rotated token;
        // otherwise every request would retry with an already-expired token.
        if (epoch === sessionEpoch.current) { tokenRef.current = firebaseToken; setToken(firebaseToken); }
        return { accessToken: firebaseToken, permanent: false };
      }
      return { accessToken: null, permanent: true };
    })();
    refreshInFlight.current = pending;
    try {
      return await pending;
    } finally {
      if (refreshInFlight.current === pending) refreshInFlight.current = null;
    }
  };

  const authenticatedFetch = async (
    url: string,
    init: Parameters<typeof fetch>[1] = {},
    timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
  ): Promise<Response> => {
    const requestEpoch = sessionEpoch.current;
    const currentToken = tokenRef.current;
    if (!currentToken) return apiFetch(url, init, timeoutMs);
    const withToken = (accessToken: string) => {
      const headers = new Headers(init.headers);
      headers.set("Authorization", "Bearer " + accessToken);
      return { ...init, headers };
    };
    const response = await apiFetch(url, withToken(currentToken), timeoutMs);
    if (response.status !== 401) return response;
    if (requestEpoch !== sessionEpoch.current) return response;
    const refreshed = await refreshSession();
    if (!refreshed.accessToken) {
      if (refreshed.permanent && requestEpoch === sessionEpoch.current) await signOut();
      return response;
    }
    if (requestEpoch !== sessionEpoch.current) return response;
    const retried = await apiFetch(url, withToken(refreshed.accessToken), timeoutMs);
    if (retried.status === 401 && requestEpoch === sessionEpoch.current) await signOut();
    return retried;
  };

  useEffect(() => {
    if (!token || screen === "Today") return;
    const subscription = BackHandler.addEventListener("hardwareBackPress", () => { setScreen("Today"); return true; });
    return () => subscription.remove();
  }, [screen, token]);

  useEffect(() => {
    if (!token) return;
    let active = true;
    const loadQuestions = async () => {
      setQuestionLoading(true);
      setQuestionError("");
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/questions?exam_id=rrb_ntpc&limit=10&offset=0", { headers: { Authorization: "Bearer " + token } });
        const data: unknown = await response.json().catch(() => null);
        if (!response.ok) throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Unable to load verified questions.");
        if (!isQuestionPage(data)) throw new Error("Question API returned an invalid payload or incomplete source attribution.");
        if (active) {
          setQuestions(data.questions);
          setQuestionIndex(0);
          setTestOffset(0);
          setCurrentTestSize(data.questions.length);
          setTotalQuestionCount(data.total_count);
          setQuestionStrategy(data.strategy);
          setFocusTopic(data.focus_topic);
        }
      } catch (error) {
        if (active) setQuestionError(error instanceof Error ? error.message : "Unable to load verified questions.");
      } finally {
        if (active) setQuestionLoading(false);
      }
    };
    loadQuestions();
    return () => { active = false; };
  }, [Boolean(token)]);

  useEffect(() => {
    if (!token) { setTodayHome(null); setTodayError(""); return; }
    let active = true;
    const loadToday = async () => {
      setTodayLoading(true);
      setTodayError("");
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/today?exam_id=rrb_ntpc", {
          headers: { Authorization: "Bearer " + token },
        });
        const data: unknown = await response.json().catch(() => null);
        if (!response.ok) throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Today’s plan is temporarily unavailable.");
        if (!isTodayHome(data)) throw new Error("Today API returned an invalid plan.");
        if (active) setTodayHome(data);
      } catch (error) {
        if (active) setTodayError(error instanceof Error ? error.message : "Today’s plan is temporarily unavailable.");
      } finally {
        if (active) setTodayLoading(false);
      }
    };
    loadToday();
    return () => { active = false; };
  }, [Boolean(token), todayRetry]);

  useEffect(() => {
    if (!token) return;
    let active = true;
    const loadSummary = async () => {
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/attempts/summary", {
          headers: { Authorization: "Bearer " + token },
        });
        if (!response.ok) throw new Error("Attempt summary is not available yet.");
        const data: unknown = await response.json().catch(() => null);
        if (!isAttemptSummary(data)) throw new Error("Analytics API returned an invalid summary payload.");
        if (active) setSummary(data);
      } catch {
        if (active) setSummary(null);
      }
    };
    loadSummary();
    return () => { active = false; };
  }, [Boolean(token)]);

  useEffect(() => {
    if (!token) { setAttemptHistory([]); return; }
    let active = true;
    const loadHistory = async () => {
      setHistoryLoading(true);
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/attempts/history?exam_id=rrb_ntpc&limit=20&offset=0", {
          headers: { Authorization: "Bearer " + token },
        });
        if (!response.ok) throw new Error("Attempt history is not available.");
        const data: unknown = await response.json().catch(() => null);
        if (!isAttemptHistory(data)) throw new Error("History API returned an invalid payload.");
        if (active) setAttemptHistory(data.attempts);
      } catch {
        if (active) setAttemptHistory([]);
      } finally {
        if (active) setHistoryLoading(false);
      }
    };
    loadHistory();
    return () => { active = false; };
  }, [Boolean(token), screen]);

  useEffect(() => {
    sessionDeadline.current = null;
    setRemainingSeconds(480);
  }, [Boolean(token)]);

  useEffect(() => {
    if (!token || questions.length === 0 || screen !== "Practice") return;
    if (sessionDeadline.current === null) {
      sessionDeadline.current = Date.now() + 8 * 60 * 1000;
      setRemainingSeconds(480);
    }
    const tick = () => {
      const deadline = sessionDeadline.current;
      if (deadline !== null) {
        setRemainingSeconds(Math.max(0, Math.ceil((deadline - Date.now()) / 1000)));
      }
    };
    tick();
    const interval = setInterval(tick, 1000);
    return () => clearInterval(interval);
  }, [Boolean(token), questions.length, screen]);

  useEffect(() => {
    hintRequestId.current += 1;
    setSelectedAnswer("");
    setFeedback(null);
    setHint("");
    setHintLoading(false);
    questionStartedAt.current = Date.now();
  }, [questionIndex]);


  if (sessionLoading) {
    return <SafeAreaView style={s.safe}><StatusBar barStyle="light-content" backgroundColor={C.bg}/><View style={s.loadingScreen}><ActivityIndicator color={C.teal} size="large"/><Text style={s.statusText}>Preparing your secure session…</Text></View></SafeAreaView>;
  }

  if (!token) {
    return (
      <SafeAreaView style={s.safe}>
        <StatusBar barStyle="light-content" backgroundColor={C.bg}/>
        <KeyboardAvoidingView style={s.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
          <ScreenContainer contentContainerStyle={[s.authPage,{paddingHorizontal:pageGutter,paddingTop:pageTopInset,width:"100%",maxWidth:layout.comfortableReadingWidth,alignSelf:"center"}]} keyboardShouldPersistTaps="handled">
            <View style={s.minimalAuth}>
              <Text style={s.brand}>TAYAR<Text style={{color:C.teal}}>.AI</Text></Text>
              <SurfaceCard>
                {!otpSent ? <>
                  <FormField value={phone} onChangeText={(value) => { const digits = value.replace(/\D/g, "").replace(/^91/, "").slice(0, 10); setPhone(`+91 ${digits}`); }} placeholder="Phone number" keyboardType="phone-pad" textContentType="telephoneNumber" accessibilityLabel="Indian phone number" editable={!authLoading} onSubmitEditing={sendOtp} returnKeyType="next"/>
                  <TouchableOpacity onPress={sendOtp} disabled={authLoading} accessibilityRole="button" style={[s.primaryButton,authLoading&&s.dimmed]}>{authLoading ? <ActivityIndicator color={C.bg}/> : <Text style={s.primaryButtonText}>Continue</Text>}</TouchableOpacity>
                </> : <>
                  <FormField value={otp} onChangeText={(value) => setOtp(value.replace(/\D/g, "").slice(0,10))} placeholder="SMS code" keyboardType="number-pad" textContentType="oneTimeCode" accessibilityLabel="SMS verification code" editable={!authLoading} onSubmitEditing={verifyOtp} returnKeyType="done"/>
                  <TouchableOpacity onPress={verifyOtp} disabled={authLoading} accessibilityRole="button" style={[s.primaryButton,authLoading&&s.dimmed]}>{authLoading ? <ActivityIndicator color={C.bg}/> : <Text style={s.primaryButtonText}>Verify</Text>}</TouchableOpacity>
                  <TouchableOpacity onPress={sendOtp} disabled={authLoading} style={s.modeSwitch} accessibilityRole="button"><Text style={s.modeText}>Resend code</Text></TouchableOpacity>
                  <TouchableOpacity accessibilityRole="button" onPress={() => {setOtpSent(false);setOtp("");setAuthMessage("");setAuthError(false);}} style={s.modeSwitch}><Text style={s.modeText}>Change number</Text></TouchableOpacity>
                </>}
                <View style={s.authDivider}><View style={s.authDividerLine}/><Text style={s.authDividerText}>OR</Text><View style={s.authDividerLine}/></View>
                <TouchableOpacity onPress={signInWithGoogle} disabled={authLoading} accessibilityRole="button" style={[s.googleButton,authLoading&&s.dimmed]}><Text style={s.googleButtonText}>Continue with Google</Text></TouchableOpacity>
                {authMessage !== "" && <Text accessibilityRole="alert" style={[s.authMessage,{color:authError?C.red:C.teal}]}>{authMessage}</Text>}
              </SurfaceCard>
            </View>
          </ScreenContainer>
        </KeyboardAvoidingView>
      </SafeAreaView>
    );
  }

  const submitAnswer = async () => {
    const question = questions[questionIndex];
    if (!question || !selectedAnswer || !token || feedback) return;
    if (remainingSeconds <= 0 && !answerRequestKeys.current.has(question.id)) {
      setQuestionError("This 8-minute practice set has ended. Restart the set to continue.");
      return;
    }
    const requestEpoch = sessionEpoch.current;
    setAnswerLoading(true);
    setQuestionError("");
    try {
      // Persist the entire logical request locally so retries after a lost response
      // reuse both the idempotency key and the exact original payload.
      let submission = answerRequestKeys.current.get(question.id);
      if (!submission) {
        submission = {
          idempotencyKey: createIdempotencyKey(),
          answer_given: selectedAnswer,
          elapsed_ms: Math.max(0, Date.now() - questionStartedAt.current),
        };
        answerRequestKeys.current.set(question.id, submission);
      } else if (submission.answer_given !== selectedAnswer) {
        setQuestionError("A previous submission may already have been saved. Retry the same answer to confirm it before changing your response.");
        return;
      }
      const response = await authenticatedFetch(API_BASE_URL + "/v1/questions/" + question.id + "/answer", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + token,
          "Idempotency-Key": submission.idempotencyKey,
        },
        body: JSON.stringify({
          answer_given: submission.answer_given,
          elapsed_ms: submission.elapsed_ms,
        }),
      });
      const data: unknown = await response.json().catch(() => null);
      if (!response.ok) {
        if (response.status === 401) {
          // authenticatedFetch owns refresh and permanent-session cleanup. Do not
          // sign out here: a transient refresh failure must remain retryable.
          throw new Error("Could not authorize this request. Please retry; if your session expired, sign in again.");
        }
        throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Unable to submit this answer.");
      }
      if (!isAnswerFeedback(data)) throw new Error("Answer API returned an invalid grading or persistence confirmation.");
      answerRequestKeys.current.delete(question.id);
      if (requestEpoch !== sessionEpoch.current || activeQuestionIdRef.current !== question.id) return;
      setFeedback(data);
      setTodayRetry(v => v + 1);
      try {
        // Fetch independent analytics endpoints concurrently to reduce post-answer wait time.
        const [summaryResponse, historyResponse] = await Promise.all([
          authenticatedFetch(API_BASE_URL + "/v1/attempts/summary", {
            headers: { Authorization: "Bearer " + token },
          }),
          authenticatedFetch(API_BASE_URL + "/v1/attempts/history?exam_id=rrb_ntpc&limit=20&offset=0", {
            headers: { Authorization: "Bearer " + token },
          }),
        ]);
        if (requestEpoch !== sessionEpoch.current || activeQuestionIdRef.current !== question.id) return;
        if (summaryResponse.ok) {
          const summaryData: unknown = await summaryResponse.json().catch(() => null);
          if (requestEpoch === sessionEpoch.current && isAttemptSummary(summaryData)) setSummary(summaryData);
        }
        if (historyResponse.ok) {
          const historyData: unknown = await historyResponse.json().catch(() => null);
          if (requestEpoch === sessionEpoch.current && isAttemptHistory(historyData)) setAttemptHistory(historyData.attempts);
        }
      } catch {
        // Keep the last known summary if analytics are temporarily unavailable.
      }
    } catch (error) {
      if (requestEpoch === sessionEpoch.current && activeQuestionIdRef.current === question.id) {
        setQuestionError(error instanceof Error ? error.message : "Unable to submit this answer.");
      }
    } finally {
      if (requestEpoch === sessionEpoch.current) setAnswerLoading(false);
    }
  };

  const requestHint = async () => {
    const question = questions[questionIndex];
    if (!question || !token || hintLoading || hint) return;
    const cacheKey = question.id + ":nudge";
    const cachedHint = hintCache.current.get(cacheKey);
    if (cachedHint) {
      setHint(cachedHint);
      return;
    }
    const requestEpoch = sessionEpoch.current;
    const requestId = ++hintRequestId.current;
    setHintLoading(true);
    setQuestionError("");
    try {
      const response = await authenticatedFetch(API_BASE_URL + "/v1/ai/hint", {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: "Bearer " + token },
        body: JSON.stringify({ question_id: question.id, hint_level: "nudge" }),
      });
      const data: unknown = await response.json().catch(() => null);
      if (!response.ok) throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Hint is temporarily unavailable.");
      if (!isRecord(data) || typeof data.hint !== "string" || data.hint.trim().length === 0
        || !(data.provider === null || typeof data.provider === "string")) {
        throw new Error("Hint API returned an invalid payload.");
      }
      const resolvedHint = data.hint;
      if (requestEpoch !== sessionEpoch.current || requestId !== hintRequestId.current || activeQuestionIdRef.current !== question.id) return;
      hintCache.current.set(cacheKey, resolvedHint);
      setHint(resolvedHint);
    } catch (error) {
      if (requestEpoch === sessionEpoch.current && requestId === hintRequestId.current && activeQuestionIdRef.current === question.id) {
        setQuestionError(error instanceof Error ? error.message : "Hint is temporarily unavailable.");
      }
    } finally {
      if (requestEpoch === sessionEpoch.current && requestId === hintRequestId.current) setHintLoading(false);
    }
  };

  const loadMoreQuestions = async () => {
    if (questionLoading) return;
    if (remainingSeconds <= 0) {
      setQuestionError("This 8-minute practice set has ended. Restart the set to continue.");
      return;
    }
    if (totalQuestionCount <= 0 || questions.length >= totalQuestionCount) {
      setQuestionError("You've reached the end of the currently published verified questions in this set.");
      return;
    }
    const requestEpoch = sessionEpoch.current;
    setQuestionLoading(true);
    setQuestionError("");
    try {
      // Paginate relative to this test's starting offset, not the absolute number
      // of questions loaded into memory. Cap the final page to the remaining bank.
      const nextOffset = (testOffset + questions.length) % totalQuestionCount;
      const nextLimit = Math.min(10, totalQuestionCount - questions.length);
      const response = await authenticatedFetch(API_BASE_URL + "/v1/questions?exam_id=rrb_ntpc&limit=" + nextLimit + "&offset=" + nextOffset, { headers: { Authorization: "Bearer " + token } });
      const data: unknown = await response.json().catch(() => null);
      if (!response.ok) throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Unable to load more questions.");
      if (!isQuestionPage(data)) throw new Error("Question API returned an invalid payload or incomplete source attribution.");
      if (requestEpoch !== sessionEpoch.current) return;
      const next = data.questions;
      setTotalQuestionCount(data.total_count);
      setQuestionStrategy(data.strategy);
      setFocusTopic(data.focus_topic);
      if (next.length) {
        setQuestions(current => [...current, ...next]);
        setCurrentTestSize(current => current + next.length);
        setQuestionIndex(current => current + 1);
      } else {
        setQuestionError("You've reached the end of the currently published verified questions.");
      }
    } catch (error) {
      if (requestEpoch === sessionEpoch.current) setQuestionError(error instanceof Error ? error.message : "Unable to load more questions.");
    } finally {
      if (requestEpoch === sessionEpoch.current) setQuestionLoading(false);
    }
  };

  const startNewTest = async () => {
    if (!token || questionLoading || answerLoading) return;
    const unresolvedQuestionIndex = questions.findIndex((item) => answerRequestKeys.current.has(item.id));
    if (unresolvedQuestionIndex >= 0) {
      const unresolvedQuestion = questions[unresolvedQuestionIndex];
      const pending = answerRequestKeys.current.get(unresolvedQuestion.id);
      setScreen("Practice");
      setQuestionIndex(unresolvedQuestionIndex);
      if (pending) setSelectedAnswer(pending.answer_given);
      setQuestionError("Confirm the pending answer using “Retry same answer” before starting another set.");
      return;
    }
    const requestEpoch = sessionEpoch.current;
    setScreen("Practice"); setQuestionLoading(true); setQuestionError("");
    try {
      const nextOffset = totalQuestionCount > 0 ? (testOffset + currentTestSize) % totalQuestionCount : 0;
      const response = await authenticatedFetch(API_BASE_URL + "/v1/questions?exam_id=rrb_ntpc&limit=10&offset=" + nextOffset, { headers: { Authorization: "Bearer " + token } });
      const data: unknown = await response.json().catch(() => null);
      if (!response.ok) throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Unable to start a new test.");
      if (!isQuestionPage(data)) throw new Error("Question API returned an invalid payload or incomplete source attribution.");
      if (requestEpoch !== sessionEpoch.current) return;
      const nextQuestions = data.questions;
      setQuestions(nextQuestions); setQuestionIndex(0);
      setTestOffset(nextOffset); setCurrentTestSize(nextQuestions.length);
      setTotalQuestionCount(data.total_count);
      setQuestionStrategy(data.strategy); setFocusTopic(data.focus_topic);
      if (nextQuestions.length === 0) throw new Error("No additional verified questions are available in this test cycle.");
      setSelectedAnswer(""); setFeedback(null); setHint(""); sessionDeadline.current = Date.now() + 480000;
      setRemainingSeconds(480); questionStartedAt.current = Date.now();
    } catch (error) { if (requestEpoch === sessionEpoch.current) setQuestionError(error instanceof Error ? error.message : "Unable to start a new test."); }
    finally { if (requestEpoch === sessionEpoch.current) setQuestionLoading(false); }
  };

  const checkService = async (key: string, path: string) => {
    setServiceChecks(current => ({ ...current, [key]: { status: "checking", detail: "Checking endpoint contract…" } }));
    try {
      const response = await (token ? authenticatedFetch(API_BASE_URL + path, { headers: { Authorization: "Bearer " + token } }, 12000) : apiFetch(API_BASE_URL + path, {}, 12000));
      let healthy = false;
      let detail = `HTTP ${response.status} · request failed`;

      if (!response.ok) {
        const notReady = path === "/health/ready" && response.status === 503;
        detail = response.status === 401
          ? "HTTP 401 · sign in to verify this protected endpoint"
          : notReady
            ? "HTTP 503 · dependency readiness check failed"
            : `HTTP ${response.status} · endpoint contract failed`;
      } else {
        const body: any = await response.json().catch(() => null);
        if (key === "health") {
          healthy = body?.status === "ok" && body?.service === "tayar-ai-api";
          detail = healthy ? "HTTP 200 · liveness payload validated" : "HTTP 200 · unexpected liveness payload";
        } else if (key === "ready") {
          const databaseReady = body?.dependencies?.supabase === "connected" || body?.dependencies?.firestore === "connected";
          healthy = body?.status === "ready" && databaseReady && body?.dependencies?.question_bank === "available";
          detail = healthy
            ? body?.dependencies?.ai_provider_configured === false
              ? "HTTP 200 · database ready; no AI provider configured"
              : "HTTP 200 · database readiness payload validated"
            : "HTTP 200 · readiness contract failed or dependencies are not ready";
        } else if (key === "config") {
          const exams = body?.supported_exams;
          const metrics = body?.adaptive_metrics;
          healthy = Array.isArray(exams) && exams.some((exam: any) => exam?.id === "rrb_ntpc")
            && Array.isArray(metrics) && metrics.length > 0
            && body?.data_backend === "firestore";
          detail = healthy ? "HTTP 200 · exam, adaptive metrics and auth configuration validated" : "HTTP 200 · required exam or auth configuration is missing";
        } else if (key === "questions") {
          const questions = body?.questions;
          healthy = body?.exam_id === "rrb_ntpc" && Array.isArray(questions) && questions.length === 1
            && Number.isInteger(body?.total_count) && body.total_count >= 1
            && typeof questions[0]?.question_text === "string" && questions[0].question_text.length > 0
            && typeof questions[0]?.source_document === "string" && questions[0].source_document.length > 0
            && !!questions[0]?.source_page && !("answer_key" in questions[0]);
          detail = healthy ? `HTTP 200 · verified question and source metadata validated (${body.total_count} available)` : "HTTP 200 · question payload, source attribution, count or answer-key protection failed";
        } else if (key === "summary") {
          healthy = Number.isInteger(body?.total_attempts) && Array.isArray(body?.topic_performance)
            && (body?.overall_accuracy_pct === null || (typeof body?.overall_accuracy_pct === "number" && body.overall_accuracy_pct >= 0 && body.overall_accuracy_pct <= 100))
            && body?.exam_id === "rrb_ntpc";
          detail = healthy ? "HTTP 200 · analytics schema and value ranges validated" : "HTTP 200 · analytics payload failed validation";
        } else if (key === "history") {
          const attempts = body?.attempts;
          healthy = body?.exam_id === "rrb_ntpc" && Array.isArray(attempts)
            && Number.isInteger(body?.limit) && Number.isInteger(body?.offset)
            && attempts.every((attempt: any) => typeof attempt?.question_text === "string"
              && typeof attempt?.is_correct === "boolean" && !("answer_key" in attempt));
          detail = healthy ? `HTTP 200 · history schema validated (${attempts.length} rows)` : "HTTP 200 · history payload or answer-key protection failed";
        }
      }

      setServiceChecks(current => ({ ...current, [key]: { status: healthy ? "online" : "attention", detail } }));
      if (key === "health") setApiStatus(healthy ? "online" : "offline");
    } catch {
      setServiceChecks(current => ({ ...current, [key]: { status: "attention", detail: "Network failure or invalid response · check service availability and logs" } }));
      if (key === "health") setApiStatus("offline");
    }
  };

  const checkAllServices = async () => {
    setServiceCheckLoading(true);
    await Promise.all([checkService("health","/health"),checkService("ready","/health/ready"),checkService("config","/v1/config")]);
    setServiceCheckLoading(false);
  };

  const timerLabel = `${Math.floor(remainingSeconds / 60)}:${String(remainingSeconds % 60).padStart(2, "0")}`;
  const lastFiveAccuracy = summary?.last_5_accuracy_pct == null ? "—" : String(summary.last_5_accuracy_pct) + "%";
  const overallAccuracy = summary?.overall_accuracy_pct == null ? "—" : String(summary.overall_accuracy_pct) + "%";
  return (
    <SafeAreaView style={s.safe}>
      <StatusBar barStyle="dark-content" backgroundColor={C.bg}/>
      <View style={{flex:1}}>
      <ScreenContainer style={s.contentScroll} contentContainerStyle={[s.page,{paddingHorizontal:pageGutter,paddingTop:pageTopInset,width:"100%",maxWidth:contentMaxWidth,alignSelf:"center"}]} keyboardShouldPersistTaps="handled">
        <View style={s.top} accessibilityRole="header">
          <View style={s.brandCopy}>
            <Text style={s.brand}>TAYAR<Text style={{color:C.teal}}>.AI</Text></Text>
            <Text style={s.kicker}>PERSONAL EXAM PREPARATION</Text>
          </View>
          <TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Services")} accessibilityLabel="Open profile and settings" style={s.avatar}><Text style={{color:C.teal,fontWeight:"900",fontSize:17}}>{getFirebaseUser()?.displayName?.trim().charAt(0).toUpperCase() || "•"}</Text></TouchableOpacity>
        </View>
        <ServiceStatus status={apiStatus}/>
        
        {screen === "Today" && <>
        
        
        <PageHeader eyebrow="YOUR STUDY SPACE" leadingContent={<Text style={s.greeting}>{new Date().getHours()<12?"Good morning":new Date().getHours()<17?"Good afternoon":"Good evening"} 👋</Text>} title="What will you practise today?" description="One focused set is enough to keep moving." compact={compactWidth} />
        <View style={s.examHero}>
          <View style={s.examHeroTop}><View style={s.examLogo}><Text style={s.examLogoText}>RRB</Text></View><View style={s.examHeroCopy}><Text style={s.examEyebrow}>PREPARING FOR</Text><Text style={s.examName}>RRB NTPC</Text></View></View>
        </View>
        {todayLoading ? <View style={s.todayStateCard}><View style={s.todaySkeleton}><View style={s.skeletonLineWide}/><View style={s.skeletonLine}/><View style={s.skeletonBlock}/></View></View> : todayError ? <View style={s.todayStateCard}><Text style={s.tag}>TODAY’S PLAN</Text><Text style={s.cardTitle}>Your plan is temporarily unavailable</Text><Text style={s.body}>{todayError}</Text><ActionButton label="Retry today’s plan" onPress={() => setTodayRetry(v => v + 1)} /><ActionButton label="Open practice" onPress={() => setScreen("Practice")} variant="secondary" /></View> : <>
          <View style={s.todayGoalCard}>
            <View style={s.todayCardHeader}><View><Text style={s.todayEyebrow}>TODAY’S GOAL</Text><Text style={s.todayGoalTitle}>{todayHome?.goal.completed_questions ?? 0} of {todayHome?.goal.target_questions ?? 10} questions</Text></View><View style={s.streakPill}><Text style={s.streakGlyph}>✦</Text><Text style={s.streakText}>{todayHome?.goal.streak_days ?? 0} day streak</Text></View></View>
            <View style={s.goalTrack}><View style={[s.goalFill,{width:`${todayHome?.goal.progress_pct ?? 0}%`}]}/></View>
            <Text style={s.todayGoalDetail}>{todayHome?.goal.progress_pct ? `${todayHome.goal.progress_pct}% complete · keep your momentum.` : "A short verified set is ready when you are."}</Text>
            <Text style={s.todayContentMeta}>{todayHome ? `${todayHome.content.verified_question_count} verified questions · ${todayHome.content.bank_version}` : "Source-verified practice content"}</Text>
          </View>
          <Text style={s.section}>Your next best step</Text>
          <TouchableOpacity accessibilityRole="button" accessibilityLabel="Open practice" onPress={() => setScreen("Practice")} activeOpacity={0.86} style={s.continueCard}>
            <View style={s.continueIcon}><Text style={s.continueGlyph}>▶</Text></View><View style={s.continueCopy}><Text style={s.continueEyebrow}>RECOMMENDED FOR YOU</Text><Text style={s.continueTitle}>Open practice</Text><Text style={s.continueDetail}>{questions.length ? "Open your current practice workspace." : "Practice with source-verified questions."}</Text></View><Text style={s.continueArrow}>›</Text>
          </TouchableOpacity>
          <View style={s.recommendationCard}><View style={s.recommendationIcon}><Text style={s.recommendationGlyph}>↗</Text></View><View style={{flex:1}}><Text style={s.todayEyebrow}>SMART FOCUS</Text><Text style={s.recommendationTitle}>{todayHome?.recommendation.title || "Build your baseline"}</Text><Text style={s.recommendationDetail}>{todayHome?.recommendation.detail || "Your next recommendation will appear after a few answers."}</Text></View><TouchableOpacity accessibilityRole="button" onPress={() => todayHome?.recommendation.action === "start_practice" ? setScreen("Practice") : setScreen("Revision")} style={s.recommendationButton}><Text style={s.recommendationButtonText}>Open</Text></TouchableOpacity></View>
          <View style={s.sectionHeader}><Text style={s.section}>Your progress</Text><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Progress")}><Text style={s.seeAll}>View all ›</Text></TouchableOpacity></View>
          <View style={s.grid}><Metric label="ACCURACY" value={todayHome?.metrics.overall_accuracy_pct == null ? overallAccuracy : `${todayHome.metrics.overall_accuracy_pct}%`} color={C.teal}/><Metric label="LAST 5" value={todayHome?.metrics.last_5_accuracy_pct == null ? lastFiveAccuracy : `${todayHome.metrics.last_5_accuracy_pct}%`} color={C.blue}/><Metric label="QUESTIONS" value={todayHome ? String(todayHome.metrics.total_attempts) : "—"} color={C.amber}/></View>
          <View style={s.sectionHeader}><Text style={s.section}>Explore courses</Text><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Learn")}><Text style={s.seeAll}>See all</Text></TouchableOpacity></View>
          <HomeCourseRail courses={courses} onCourse={course => { if (course.id === "rrb_ntpc" && course.status === "published") setScreen("Practice"); else { setCourseFilter(course.id.startsWith("ssc_") ? "SSC" : "All"); setScreen("Learn"); } }} />
          <Text style={s.section}>Quick actions</Text>
          <View style={s.shortcutGrid}><Shortcut title="Practice" detail="Fresh timed set" onPress={startNewTest}/><Shortcut title="Progress" detail="Accuracy and trends" onPress={() => setScreen("Progress")}/><Shortcut title="Revision" detail="Review weak topics" onPress={() => setScreen("Revision")}/><Shortcut title="Learn" detail="Topics and exam paths" onPress={() => setScreen("Learn")}/></View>
        </>}
        </>}
        {screen === "Learn" && <LearnScreen courses={courses} courseFilter={courseFilter} onFilter={setCourseFilter} onPractice={() => setScreen("Practice")} compactWidth={compactWidth} />}
        {screen === "Practice" && <>
          {learnerServicesEnabled && <SavedPractice key={sessionEpoch.current} baseUrl={API_BASE_URL} fetcher={authenticatedFetch} />}
        <PageHeader eyebrow="RRB NTPC · QUANTITATIVE APTITUDE" title="Practice with purpose." description="Timed sets · verified questions · worked solutions" compact={compactWidth} />
        <SurfaceCard>
          <Text style={s.tag}>SOURCE-VERIFIED CONTENT</Text>
          <Text style={s.small}>{questionStrategy === "weak_topic_focus" && focusTopic ? `Adaptive focus · ${focusTopic.topic} · ${focusTopic.accuracy_pct}% recent accuracy` : questionStrategy === "mixed_baseline" && focusTopic ? `Mixed set · ${focusTopic.topic} needs attention; the verified bank is still too small for a full focused set.` : "Mixed verified practice · question focus adapts as your attempt history grows."}</Text>
          {questions.length > 0 && <>
            <View style={s.timerRow}>
              <View><Text style={s.timerCaption}>8-MINUTE PRACTICE SET</Text><Text style={[s.timerValue,remainingSeconds<=60&&{color:C.red}]}>{timerLabel}</Text></View>
              <TouchableOpacity accessibilityRole="button" disabled={answerLoading||questionLoading} onPress={() => Alert.alert("Start a new set?", "Your saved answers will remain in your history. The current set will be replaced.", [{text:"Cancel",style:"cancel"},{text:"Start new set",onPress:()=>{void startNewTest();}}])} style={s.timerReset}><Text style={s.hintButtonText}>Restart set</Text></TouchableOpacity>
            </View>
            {remainingSeconds===0&&<Text style={[s.authMessage,{color:C.red}]}>Time is up. Restart the set to continue practicing.</Text>}
          </>}
          {questionLoading && questions.length === 0 ? <ActivityIndicator color={C.teal} style={{marginTop:18}}/> :
            questionError && questions.length === 0 ? <Text style={[s.body,{marginTop:12}]}>{questionError}</Text> :
            questions.length === 0 ? <Text style={[s.body,{marginTop:12}]}>No verified active questions are published yet. This workspace will only show questions verified against the uploaded railway PDFs.</Text> :
            <>
              <Text style={s.small}>QUESTION {questionIndex + 1} OF {questions.length}</Text>
              <Text style={s.cardTitle}>{questions[questionIndex].question_text}</Text>
              {!feedback && <TouchableOpacity accessibilityRole="button" onPress={requestHint} disabled={hintLoading||!!hint} style={s.hintButton}>{hintLoading?<ActivityIndicator color={C.teal}/>:<Text style={s.hintButtonText}>{hint?"Hint used":"Need a hint?"}</Text>}</TouchableOpacity>}
              {hint!==""&&<View style={s.hintPanel}><Text style={s.tag}>HINT</Text><Text style={s.body}>{hint}</Text></View>}
              {(questions[questionIndex].options || []).map((option, idx) => {
                const raw = typeof option === "string" ? option : (option.text || option.value || option.label || option.key || "");
                const key = optionAnswerKey(idx);
                return <TouchableOpacity accessibilityRole="button" key={idx} accessibilityState={{selected:selectedAnswer===key,disabled:!!feedback || answerLoading || answerRequestKeys.current.has(questions[questionIndex].id)}} disabled={!!feedback || answerLoading || answerRequestKeys.current.has(questions[questionIndex].id)} onPress={() => setSelectedAnswer(key)} style={[s.option,selectedAnswer===key&&s.optionSelected]}>
                  <Text style={[s.optionText,selectedAnswer===key&&s.optionTextSelected]}>{raw}</Text>
                </TouchableOpacity>;
              })}
              {feedback && <View style={[s.feedback,{borderColor:feedback.is_correct?C.teal:C.red}]}>
                <Text style={[s.feedbackTitle,{color:feedback.is_correct?C.teal:C.red}]}>{feedback.is_correct?"Correct answer":"Not quite — review the method"}</Text>
                <Text style={s.body}>Answer: {feedback.answer_key}</Text>
                {feedback.solution_steps?.map((step,i)=><Text key={i} style={s.body}>{i+1}. {step}</Text>)}
                <Text style={s.small}>Source: {feedback.source_document}{feedback.source_page?" · page "+feedback.source_page:""}</Text>
              </View>}
              {questionError!==""&&<Text style={[s.authMessage,{color:C.red}]}>{questionError}</Text>}
              {!feedback ? <TouchableOpacity accessibilityRole="button" disabled={!selectedAnswer||answerLoading||(remainingSeconds===0&&!answerRequestKeys.current.has(questions[questionIndex].id))} onPress={submitAnswer} style={[s.primaryButton,(!selectedAnswer||answerLoading)&&s.dimmed]}>{answerLoading?<ActivityIndicator color={C.bg}/>:<Text style={s.primaryButtonText}>{answerRequestKeys.current.has(questions[questionIndex].id) ? "Retry same answer" : "Submit answer"}</Text>}</TouchableOpacity> :
                <TouchableOpacity accessibilityRole="button" onPress={questionIndex+1<questions.length?()=>setQuestionIndex(i=>i+1):loadMoreQuestions} disabled={questionLoading} style={s.primaryButton}>{questionLoading?<ActivityIndicator color={C.bg}/>:<Text style={s.primaryButtonText}>{questionIndex+1<questions.length?"Next question":"Load more questions"}</Text>}</TouchableOpacity>}
            </>
          }
          {questionError!==""&&questions.length===0&&<Text style={[s.authMessage,{color:C.red}]}>{questionError}</Text>}
          <ActionButton label="Start a new test / restart set ↻" disabled={answerLoading||questionLoading} onPress={() => Alert.alert("Start a new set?", "Your saved answers will remain in your history.", [{text:"Cancel",style:"cancel"},{text:"Start new set",onPress:()=>{void startNewTest();}}])} variant="secondary" />
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Progress")} style={s.crossLink}><Text style={s.crossLinkText}>View analytics →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Revision")} style={s.crossLink}><Text style={s.crossLinkText}>Revision plan →</Text></TouchableOpacity></View>
        </SurfaceCard>
        </>}
        {screen === "Progress" && <>
          <PageHeader eyebrow="YOUR GROWTH" title={"Look how far\nyou can go."} description="Real progress from your saved practice. Every attempt counts." compact={compactWidth} /><View style={s.progressWelcome}><Text style={s.progressWelcomeTitle}>{summary && summary.total_attempts > 0 ? "You are building consistency." : "Your progress story starts with one answer."}</Text><Text style={s.progressWelcomeText}>{summary && summary.total_attempts > 0 ? `${summary.total_attempts} answers recorded so far. Keep learning from every attempt.` : "Complete a short practice set to unlock your personal performance insights."}</Text></View>
          <View style={s.grid}><Metric label="OVERALL ACCURACY" value={overallAccuracy} color={C.teal}/><Metric label="LAST 5 ATTEMPTS" value={lastFiveAccuracy} color={C.blue}/><Metric label="QUESTIONS ANSWERED" value={summary?String(summary.total_attempts):"0"} color={C.teal}/><Metric label="AVG. RESPONSE TIME" value={summary?.average_time_seconds==null?"—":String(summary.average_time_seconds)+"s"} color={C.blue}/><Metric label="REPEAT ACCURACY" value={summary?.repeat_accuracy_pct==null?"—":String(summary.repeat_accuracy_pct)+"%"} color={C.amber}/></View><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Revision")} activeOpacity={0.82} style={s.revisionBanner}><View style={s.revisionIcon}><Text style={s.revisionGlyph}>↻</Text></View><View style={{flex:1}}><Text style={s.revisionTitle}>Your revision plan</Text><Text style={s.revisionText}>{summary?.weakest_topic ? `Focus on ${summary.weakest_topic.topic} next.` : "Your weak topics will appear here as you practise."}</Text></View><Text style={s.revisionArrow}>›</Text></TouchableOpacity>
          <SurfaceCard><Text style={s.cardTitle}>Topic performance</Text>{summary?.topic_performance?.length?summary.topic_performance.map(topic=><View key={topic.slug} style={s.topicRow}><View style={s.topicHeader}><Text style={s.topicName}>{topic.topic}</Text><Text style={s.topicAccuracy}>{topic.accuracy_pct}%</Text></View><View style={s.topicTrack}><View style={[s.topicFill,{width:percentWidth(topic.accuracy_pct)}]}/></View><Text style={s.small}>{topic.attempts} attempts · {topic.average_time_seconds}s average response time</Text></View>):<Text style={s.body}>Topic analytics appear after verified answers have been submitted and saved.</Text>}<Text style={[s.small,{marginTop:12}]}>Repeat accuracy is a simple signal from repeated questions, not a formal memory-retention score.</Text></SurfaceCard>
          <SurfaceCard>
            <View style={s.serviceHeading}><Text style={s.cardTitle}>Recent answer history</Text></View>
            {historyLoading ? <ActivityIndicator color={C.teal} style={{marginTop:12}}/> : attemptHistory.length ? attemptHistory.slice(0,10).map((attempt,index)=><View key={attempt.question_id + "-" + index} style={s.historyRow}>
              <View style={s.serviceHeading}><Text style={[s.historyResult,{color:attempt.is_correct?C.teal:C.red}]}>{attempt.is_correct?"CORRECT":"REVIEW"}</Text><Text style={s.small}>{attempt.elapsed_ms==null?"—":(attempt.elapsed_ms/1000).toFixed(1)+"s"}</Text></View>
              <Text style={s.cardTitle}>{attempt.topic}</Text>
              <Text style={s.body}>{attempt.question_text}</Text>
              <Text style={s.small}>Your answer: {attempt.answer_given || "—"} · Source: {attempt.source_document || "verified source"}{attempt.source_page ? " · page " + attempt.source_page : ""}</Text>
            </View>) : <Text style={s.body}>Your answer history will appear here after the first saved response. If it stays empty, check service readiness and sign-in status.</Text>}
            <ActionButton label="Practice again →" onPress={() => setScreen("Practice")} variant="secondary" />
          </SurfaceCard>
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={startNewTest} style={s.crossLink}><Text style={s.crossLinkText}>Practice another set →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Revision")} style={s.crossLink}><Text style={s.crossLinkText}>Review weak topics →</Text></TouchableOpacity></View>
        </>}
        {screen === "Revision" && <RevisionScreen summary={summary} learnerServicesEnabled={learnerServicesEnabled} compactWidth={compactWidth} onPractice={() => setScreen("Practice")} onProgress={() => setScreen("Progress")} />}
        {screen === "Services" && <>
          <PageHeader eyebrow="PROFILE & SUPPORT" title="Your space." description="Manage your learning experience and get help when needed." compact={compactWidth} /><SurfaceCard><Text style={s.cardTitle}>Tayar.ai learner account</Text><Text style={s.body}>Your practice history and progress are linked to your secure sign-in. Your answers remain private to your account.</Text><ActionButton label="Sign out securely" onPress={signOut} variant="danger" /></SurfaceCard>
          {process.env.EXPO_PUBLIC_ACCOUNT_LIFECYCLE_ENABLED === "true" && token && <AccountLifecycle key={sessionEpoch.current} baseUrl={API_BASE_URL} token={token} onAccepted={async receipt => {
            await signOut();
            setAuthMessage("Request received: " + receipt.request_id + ". Status: " + receipt.status + ". This is not confirmation of completed recovery or deletion.");
          }} />}
          {__DEV__ && <><PageHeader eyebrow="SERVICE CENTRE" title="Learning services." description="Check endpoints when something feels stuck." compact={compactWidth} />
          <SurfaceCard><Text style={s.cardTitle}>Backend API</Text><Text style={s.body}>{API_BASE_URL}</Text><Text style={s.small}>Prometheus metrics are restricted to authorized monitoring scrapers and are not exposed in the app.</Text><TouchableOpacity accessibilityRole="button" disabled={serviceCheckLoading} onPress={checkAllServices} style={s.primaryButton}>{serviceCheckLoading?<ActivityIndicator color={C.bg}/>:<Text style={s.primaryButtonText}>Test core service checks</Text>}</TouchableOpacity></SurfaceCard>
          {[
            {key:"health",label:"Liveness",path:"/health",description:"Is the API process responding?"},
            {key:"ready",label:"Readiness",path:"/health/ready",description:"Is the database dependency configured?"},
            {key:"config",label:"App configuration",path:"/v1/config",description:"Which exam and adaptive features are enabled?"},
            {key:"questions",label:"Verified question bank",path:"/v1/questions?exam_id=rrb_ntpc&limit=1&offset=0",description:"Can the signed-in user retrieve published verified questions?"},
            {key:"summary",label:"Analytics summary",path:"/v1/attempts/summary?exam_id=rrb_ntpc",description:"Can the API retrieve this user's exam-specific analytics?"},
            {key:"history",label:"Attempt history",path:"/v1/attempts/history?exam_id=rrb_ntpc&limit=5&offset=0",description:"Can the API retrieve recent saved answers for this user?"},
          ].map(item=>{const result=serviceChecks[item.key];return <SurfaceCard key={item.key}><View style={s.serviceHeading}><Text style={s.cardTitle}>{item.label}</Text><Text style={[s.serviceBadge,{color:result?.status==="online"?C.teal:result?.status==="attention"?C.red:C.muted}]}>{result?.status==="online"?"ONLINE":result?.status==="attention"?"CHECK":result?.status==="checking"?"TESTING":"NOT TESTED"}</Text></View><Text style={s.body}>{item.description}</Text><Text style={s.endpoint}>{item.path}</Text>{result&&<Text style={s.small}>{result.detail}</Text>}<TouchableOpacity accessibilityRole="button" onPress={() => checkService(item.key,item.path)} style={s.secondaryButton}><Text style={s.secondaryButtonText}>Test endpoint ↻</Text></TouchableOpacity></SurfaceCard>})}
          </>}
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Practice")} style={s.crossLink}><Text style={s.crossLinkText}>Back to practice →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Progress")} style={s.crossLink}><Text style={s.crossLinkText}>Open analytics →</Text></TouchableOpacity></View>
        </>}
        <Text style={s.footer}>Small steps. Strong preparation. · Tayar.ai</Text>
      </ScreenContainer>
    </View>
      <View style={[s.bottomBar,{paddingBottom:Math.max(12,insets.bottom,Math.round(8*fontScale)),paddingHorizontal:compactWidth?4:10}]}>{([{key:"Today",label:"Today",glyph:"⌂"},{key:"Learn",label:"Learn",glyph:"▤"},{key:"Practice",label:"Practice",glyph:"◎"},{key:"Progress",label:"Progress",glyph:"▥"}] as {key:AppScreen;label:string;glyph:string}[]).map(item=><TouchableOpacity key={item.key} accessibilityRole="button" accessibilityLabel={item.label} accessibilityState={{selected:screen===item.key}} onPress={()=>setScreen(item.key)} activeOpacity={0.78} style={[s.tabButton,{minWidth:layout.minimumTouchTarget,minHeight:layout.minimumTabHeight}]}><View style={[s.tabIconWrap,screen===item.key&&s.tabIconActive]}><Text style={[s.tabGlyph,screen===item.key&&s.tabGlyphActive]}>{item.glyph}</Text></View><Text style={[s.tabLabel,screen===item.key&&s.tabLabelActive]}>{item.label}</Text></TouchableOpacity>)}</View>
    </SafeAreaView>
  );
}

export default function App() {
  return <SafeAreaProvider><AppContent /></SafeAreaProvider>;
}

function percentWidth(value:number): `${number}%` {
  return `${Math.max(0, Math.min(100, value))}%`;
}

function HomeCourseRail({courses,onCourse}:{courses:Course[],onCourse:(course:Course)=>void}) {
  const visibleCourses = courses;
  const imageFor = (key:string) => key === "newspaper" ? "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=640&q=80" : key === "reasoning" ? "https://images.unsplash.com/photo-1509228468518-180dd4864904?w=640&q=80" : "https://images.unsplash.com/photo-1434030216411-0b793f4b4173?w=640&q=80";
  return <FlatList horizontal data={visibleCourses} keyExtractor={course=>course.id} showsHorizontalScrollIndicator={false} contentContainerStyle={s.courseRail} accessibilityLabel="Available courses" renderItem={({item:course})=><TouchableOpacity accessibilityRole="button" accessibilityLabel={`Open ${course.title} course`} onPress={() => onCourse(course)} activeOpacity={0.88} style={s.courseTile}>
      <Image source={{uri:imageFor(course.image_key)}} style={s.courseImage}/><View style={s.courseImageShade}/><View style={s.courseBadge}><Text style={s.courseBadgeText}>{course.status === "published"?"AVAILABLE":"CATALOGUE"}</Text></View>
      <View style={s.courseTileBody}><Text style={s.courseTileTitle}>{course.title}</Text><Text style={s.courseTileDetail}>{course.subtitle}</Text><View style={s.courseTileMeta}><Text style={s.courseTileMetaIcon}>◉</Text><Text style={s.courseTileMetaText}>{course.question_count ? `${course.question_count} verified questions` : "Details available"}</Text><Text style={s.courseTileArrow}>›</Text></View></View>
    </TouchableOpacity>} />;
}

function Shortcut({title,detail,onPress}:{title:string,detail:string,onPress:()=>void}) {
  const icon = title === "Practice" ? "▶" : title === "Progress" ? "↗" : title === "Revision" ? "↺" : "▦";
  return <TouchableOpacity accessibilityRole="button" onPress={onPress} style={s.shortcut}><View style={s.shortcutTop}><View style={s.shortcutIcon}><Text style={s.shortcutGlyph}>{icon}</Text></View><Text style={s.shortcutArrow}>›</Text></View><Text style={s.shortcutTitle}>{title}</Text><Text style={s.shortcutDetail}>{detail}</Text></TouchableOpacity>;
}
function ServiceStatus({status}:{status:ApiStatus}) {
  return <View style={s.statusRow}><View style={[s.statusDot,{backgroundColor:status==="online"?C.teal:status==="offline"?C.red:C.amber}]}/><Text style={s.statusText}>{status==="online"?"Learning services connected":status==="offline"?"Service unavailable · retry later":"Connecting to learning services…"}</Text></View>;
}
function Metric({label,value,color}:{label:string,value:string,color:string}) {
  return <View style={s.metric}><View style={{width:7,height:7,borderRadius:4,backgroundColor:color,marginBottom:10}}/><Text style={s.metricLabel}>{label}</Text><Text style={s.metricValue}>{value}</Text></View>;
}

