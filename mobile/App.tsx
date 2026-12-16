import React, { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  Animated,
  FlatList,
  Image,
  KeyboardAvoidingView,
  Platform,
  SafeAreaView,
  ScrollView,
  StatusBar,
  StyleSheet,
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
  const screenMotion = useRef(new Animated.Value(1)).current;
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
    screenMotion.setValue(0.94);
    Animated.spring(screenMotion, { toValue: 1, friction: 8, tension: 75, useNativeDriver: true }).start();
  }, [screen]);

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
  }, [Boolean(token)]);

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
  }, [Boolean(token)]);

  useEffect(() => {
    sessionDeadline.current = null;
    setRemainingSeconds(480);
  }, [Boolean(token)]);

  useEffect(() => {
    if (!token || questions.length === 0) return;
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
  }, [Boolean(token), questions.length]);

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
      <Animated.View style={{flex:1,opacity:screenMotion,transform:[{translateY:screenMotion.interpolate({inputRange:[0.94,1],outputRange:[12,0]})}]}}>
      <ScreenContainer style={s.contentScroll} contentContainerStyle={[s.page,{paddingHorizontal:pageGutter,paddingTop:pageTopInset,width:"100%",maxWidth:contentMaxWidth,alignSelf:"center"}]} keyboardShouldPersistTaps="handled">
        <View style={s.top} accessibilityRole="header">
          <View style={s.brandCopy}>
            <Text style={s.brand}>TAYAR<Text style={{color:C.teal}}>.AI</Text></Text>
            <Text style={s.kicker}>PERSONAL EXAM PREPARATION</Text>
          </View>
          <TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Services")} accessibilityLabel="Open profile and settings" style={s.avatar}><Text style={{color:C.teal,fontWeight:"900",fontSize:17}}>V</Text></TouchableOpacity>
        </View>
        <ServiceStatus status={apiStatus}/>
        
        {screen === "Today" && <>
        
        
        <PageHeader eyebrow="YOUR STUDY SPACE" leadingContent={<Text style={s.greeting}>{new Date().getHours()<12?"Good morning":new Date().getHours()<17?"Good afternoon":"Good evening"} 👋</Text>} title="What will you practise today?" description="One focused set is enough to keep moving." compact={compactWidth} />
        <View style={s.examHero}>
          <View style={s.examHeroTop}><View style={s.examLogo}><Text style={s.examLogoText}>RRB</Text></View><View style={s.examHeroCopy}><Text style={s.examEyebrow}>PREPARING FOR</Text><Text style={s.examName}>RRB NTPC</Text></View><Text style={s.chevron}>⌄</Text></View>
        </View>
        {todayLoading ? <View style={s.todayStateCard}><View style={s.todaySkeleton}><View style={s.skeletonLineWide}/><View style={s.skeletonLine}/><View style={s.skeletonBlock}/></View></View> : todayError ? <View style={s.todayStateCard}><Text style={s.tag}>TODAY’S PLAN</Text><Text style={s.cardTitle}>Your plan is temporarily unavailable</Text><Text style={s.body}>{todayError}</Text><ActionButton label="Try practice anyway" onPress={startNewTest} variant="secondary" /></View> : <>
          <View style={s.todayGoalCard}>
            <View style={s.todayCardHeader}><View><Text style={s.todayEyebrow}>TODAY’S GOAL</Text><Text style={s.todayGoalTitle}>{todayHome?.goal.completed_questions ?? 0} of {todayHome?.goal.target_questions ?? 10} questions</Text></View><View style={s.streakPill}><Text style={s.streakGlyph}>✦</Text><Text style={s.streakText}>{todayHome?.goal.streak_days ?? 0} day streak</Text></View></View>
            <View style={s.goalTrack}><View style={[s.goalFill,{width:`${todayHome?.goal.progress_pct ?? 0}%`}]}/></View>
            <Text style={s.todayGoalDetail}>{todayHome?.goal.progress_pct ? `${todayHome.goal.progress_pct}% complete · keep your momentum.` : "A short verified set is ready when you are."}</Text>
            <Text style={s.todayContentMeta}>{todayHome ? `${todayHome.content.verified_question_count} verified questions · ${todayHome.content.bank_version}` : "Source-verified practice content"}</Text>
          </View>
          <Text style={s.section}>Your next best step</Text>
          <TouchableOpacity accessibilityRole="button" accessibilityLabel={todayHome?.primary_action.label || "Start practice"} onPress={startNewTest} activeOpacity={0.86} style={s.continueCard}>
            <View style={s.continueIcon}><Text style={s.continueGlyph}>▶</Text></View><View style={s.continueCopy}><Text style={s.continueEyebrow}>RECOMMENDED FOR YOU</Text><Text style={s.continueTitle}>{todayHome?.primary_action.label || "Start 10 questions"}</Text><Text style={s.continueDetail}>{todayHome?.primary_action.reason || "Practice with source-verified questions."}</Text></View><Text style={s.continueArrow}>›</Text>
          </TouchableOpacity>
          <View style={s.recommendationCard}><View style={s.recommendationIcon}><Text style={s.recommendationGlyph}>↗</Text></View><View style={{flex:1}}><Text style={s.todayEyebrow}>SMART FOCUS</Text><Text style={s.recommendationTitle}>{todayHome?.recommendation.title || "Build your baseline"}</Text><Text style={s.recommendationDetail}>{todayHome?.recommendation.detail || "Your next recommendation will appear after a few answers."}</Text></View><TouchableOpacity accessibilityRole="button" onPress={() => todayHome?.recommendation.action === "start_practice" ? startNewTest() : setScreen("Revision")} style={s.recommendationButton}><Text style={s.recommendationButtonText}>Open</Text></TouchableOpacity></View>
          <View style={s.sectionHeader}><Text style={s.section}>Your progress</Text><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Progress")}><Text style={s.seeAll}>View all ›</Text></TouchableOpacity></View>
          <View style={s.grid}><Metric label="ACCURACY" value={todayHome?.metrics.overall_accuracy_pct == null ? overallAccuracy : `${todayHome.metrics.overall_accuracy_pct}%`} color={C.teal}/><Metric label="LAST 5" value={todayHome?.metrics.last_5_accuracy_pct == null ? lastFiveAccuracy : `${todayHome.metrics.last_5_accuracy_pct}%`} color={C.blue}/><Metric label="QUESTIONS" value={todayHome ? String(todayHome.metrics.total_attempts) : "—"} color={C.amber}/></View>
          <Text style={s.section}>Quick actions</Text>
          <View style={s.sectionHeader}><Text style={s.section}>Explore courses</Text><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Learn")}><Text style={s.seeAll}>See all</Text></TouchableOpacity></View>
          <HomeCourseRail courses={courses} onPractice={() => setScreen("Practice")} onLearn={() => setScreen("Learn")} />
          <Text style={s.section}>Quick actions</Text>
          <View style={s.shortcutGrid}><Shortcut title="Practice" detail="Fresh timed set" onPress={startNewTest}/><Shortcut title="Progress" detail="Accuracy and trends" onPress={() => setScreen("Progress")}/><Shortcut title="Revision" detail="Review weak topics" onPress={() => setScreen("Revision")}/><Shortcut title="Learn" detail="Topics and exam paths" onPress={() => setScreen("Learn")}/></View>
        </>}
        </>}
        {screen === "Learn" && <>
          <PageHeader eyebrow="EXAM LIBRARY" title="Choose your exam" description="Pick an exam goal and make every study session count." compact={compactWidth} />
          <View style={s.chipRow}>{["All","UPSC / State PSC","SSC","RRB","Banking","Defence"].map((chip,index)=><View key={chip} style={[s.filterChip,index===0&&s.filterChipActive]}><Text style={[s.filterChipText,index===0&&s.filterChipTextActive]}>{chip}</Text></View>)}</View>
          <Text style={s.examSectionTitle}>Railway & government exams</Text>
          <View style={s.learnHero}>
            <View style={s.learnBadge}><Text style={s.learnBadgeText}>START HERE</Text></View>
            <Text style={s.learnHeroTitle}>New to government exams?</Text>
            <Text style={s.learnHeroBody}>That’s okay. Begin with a short diagnostic, understand your strengths, then follow a simple study routine. You do not need to plan everything yourself.</Text>
            <ActionButton label="Find my starting level  →" onPress={startNewTest} variant="primary" />
          </View>
          <TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Practice")} activeOpacity={0.84} style={s.courseCard}>
            <View style={s.courseIcon}><Text style={s.courseGlyph}>▤</Text></View>
            <View style={s.courseCopy}><Text style={s.courseTitle}>RRB NTPC</Text><Text style={s.courseDescription}>Quantitative Aptitude · verified practice questions available now</Text><Text style={s.courseMeta}>AVAILABLE NOW  ·  START LEARNING →</Text></View>
          </TouchableOpacity>
          <View style={[s.courseCard,s.courseMuted]}><View style={s.courseIconMuted}><Text style={s.courseGlyphMuted}>▦</Text></View><View style={s.courseCopy}><Text style={s.courseTitle}>SSC CGL</Text><Text style={s.courseDescription}>Structured learning path and practice modules are being prepared.</Text><Text style={s.comingSoon}>COMING SOON</Text></View></View>
          <View style={[s.courseCard,s.courseMuted]}><View style={s.courseIconMuted}><Text style={s.courseGlyphMuted}>▦</Text></View><View style={s.courseCopy}><Text style={s.courseTitle}>SSC CHSL</Text><Text style={s.courseDescription}>A beginner-friendly course path is planned for this exam.</Text><Text style={s.comingSoon}>COMING SOON</Text></View></View>
          <Text style={s.section}>Your learning routine</Text>
          <SurfaceCard>
            {[
              {n:"01",title:"Learn one concept",detail:"Understand the method before memorising shortcuts."},
              {n:"02",title:"Try a few questions",detail:"Apply the concept with guided practice."},
              {n:"03",title:"Review every mistake",detail:"See why an answer is right and what to improve."},
              {n:"04",title:"Return and revise",detail:"Revisit difficult topics after a gap."},
            ].map((step,index)=><View key={step.n} style={s.learningStep}><View style={s.stepNumber}><Text style={s.stepNumberText}>{step.n}</Text></View><View style={s.stepCopy}><Text style={s.stepTitle}>{step.title}</Text><Text style={s.small}>{step.detail}</Text></View>{index<3&&<View style={s.stepConnector}/>}</View>)}
          </SurfaceCard>
          <Text style={s.section}>Learn with us in Nizamabad</Text>
          <View style={s.classroomCard}><Text style={s.classroomEyebrow}>OFFLINE + ONLINE LEARNING</Text><Text style={s.classroomTitle}>A teacher beside you. A plan in your pocket.</Text><Text style={s.classroomBody}>Use the app for daily practice and progress. Join classroom learning for guided teaching, doubt clearing and personal support at our Nizamabad coaching centre.</Text><View style={s.classroomPill}><Text style={s.classroomPillText}>NIZAMABAD · TELANGANA</Text></View></View>
        </>}
        {screen === "Practice" && <>
          {learnerServicesEnabled && <SavedPractice key={sessionEpoch.current} baseUrl={API_BASE_URL} fetcher={authenticatedFetch} />}
        <PageHeader eyebrow="RRB NTPC · QUANTITATIVE APTITUDE" title="Practice with purpose." description="Timed sets · verified questions · worked solutions" compact={compactWidth} />
        <SurfaceCard>
          <Text style={s.tag}>SOURCE-VERIFIED CONTENT</Text>
          <Text style={s.small}>{questionStrategy === "weak_topic_focus" && focusTopic ? `Adaptive focus · ${focusTopic.topic} · ${focusTopic.accuracy_pct}% recent accuracy` : questionStrategy === "mixed_baseline" && focusTopic ? `Mixed set · ${focusTopic.topic} needs attention; the verified bank is still too small for a full focused set.` : "Mixed verified practice · question focus adapts as your attempt history grows."}</Text>
          {questions.length > 0 && <>
            <View style={s.timerRow}>
              <View><Text style={s.timerCaption}>8-MINUTE PRACTICE SET</Text><Text style={[s.timerValue,remainingSeconds<=60&&{color:C.red}]}>{timerLabel}</Text></View>
              <TouchableOpacity accessibilityRole="button" onPress={() => {sessionDeadline.current=Date.now()+8*60*1000;setRemainingSeconds(480);setQuestionIndex(0);setSelectedAnswer("");setFeedback(null);setHint("");setQuestionError("");questionStartedAt.current=Date.now();}} style={s.timerReset}><Text style={s.hintButtonText}>Restart set</Text></TouchableOpacity>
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
                const match = typeof option === "string" ? option.match(/^\s*([A-Za-z0-9]+)[.)：:]?\s*/) : null;
                const key = typeof option === "string" ? ((match || [])[1] || raw) : (option.key || option.label || String.fromCharCode(65 + idx));
                return <TouchableOpacity accessibilityRole="button" key={idx} disabled={!!feedback || answerLoading || answerRequestKeys.current.has(questions[questionIndex].id)} onPress={() => setSelectedAnswer(key)} style={[s.option,selectedAnswer===key&&s.optionSelected]}>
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
              {!feedback ? <TouchableOpacity accessibilityRole="button" disabled={!selectedAnswer||answerLoading||remainingSeconds===0} onPress={submitAnswer} style={[s.primaryButton,(!selectedAnswer||answerLoading)&&s.dimmed]}>{answerLoading?<ActivityIndicator color={C.bg}/>:<Text style={s.primaryButtonText}>{answerRequestKeys.current.has(questions[questionIndex].id) ? "Retry same answer" : "Submit answer"}</Text>}</TouchableOpacity> :
                <TouchableOpacity accessibilityRole="button" onPress={questionIndex+1<questions.length?()=>setQuestionIndex(i=>i+1):loadMoreQuestions} disabled={questionLoading} style={s.primaryButton}>{questionLoading?<ActivityIndicator color={C.bg}/>:<Text style={s.primaryButtonText}>{questionIndex+1<questions.length?"Next question":"Load more questions"}</Text>}</TouchableOpacity>}
            </>
          }
          {questionError!==""&&questions.length===0&&<Text style={[s.authMessage,{color:C.red}]}>{questionError}</Text>}
          <ActionButton label="Start a new test / restart set ↻" onPress={startNewTest} variant="secondary" />
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Progress")} style={s.crossLink}><Text style={s.crossLinkText}>View analytics →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Revision")} style={s.crossLink}><Text style={s.crossLinkText}>Revision plan →</Text></TouchableOpacity></View>
        </SurfaceCard>
        </>}
        {screen === "Progress" && <>
          <PageHeader eyebrow="YOUR GROWTH" title={"Look how far\nyou can go."} description="Real progress from your saved practice. Every attempt counts." compact={compactWidth} /><View style={s.progressWelcome}><Text style={s.progressWelcomeTitle}>{summary && summary.total_attempts > 0 ? "You are building consistency." : "Your progress story starts with one answer."}</Text><Text style={s.progressWelcomeText}>{summary && summary.total_attempts > 0 ? `${summary.total_attempts} answers recorded so far. Keep learning from every attempt.` : "Complete a short practice set to unlock your personal performance insights."}</Text></View>
          <View style={s.grid}><Metric label="OVERALL ACCURACY" value={overallAccuracy} color={C.teal}/><Metric label="LAST 5 ATTEMPTS" value={lastFiveAccuracy} color={C.blue}/><Metric label="QUESTIONS ANSWERED" value={summary?String(summary.total_attempts):"0"} color={C.teal}/><Metric label="AVG. RESPONSE TIME" value={summary?.average_time_seconds==null?"—":String(summary.average_time_seconds)+"s"} color={C.blue}/><Metric label="REPEAT ACCURACY" value={summary?.repeat_accuracy_pct==null?"—":String(summary.repeat_accuracy_pct)+"%"} color={C.amber}/></View><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Revision")} activeOpacity={0.82} style={s.revisionBanner}><View style={s.revisionIcon}><Text style={s.revisionGlyph}>↻</Text></View><View style={{flex:1}}><Text style={s.revisionTitle}>Your revision plan</Text><Text style={s.revisionText}>{summary?.weakest_topic ? `Focus on ${summary.weakest_topic.topic} next.` : "Your weak topics will appear here as you practise."}</Text></View><Text style={s.revisionArrow}>›</Text></TouchableOpacity>
          <SurfaceCard><Text style={s.cardTitle}>Topic performance</Text>{summary?.topic_performance?.length?summary.topic_performance.map(topic=><View key={topic.slug} style={s.topicRow}><View style={s.topicHeader}><Text style={s.topicName}>{topic.topic}</Text><Text style={s.topicAccuracy}>{topic.accuracy_pct}%</Text></View><View style={s.topicTrack}><View style={[s.topicFill,{width:percentWidth(topic.accuracy_pct)}]}/></View><Text style={s.small}>{topic.attempts} attempts · {topic.average_time_seconds}s average response time</Text></View>):<Text style={s.body}>Topic analytics appear after verified answers have been submitted and saved.</Text>}<Text style={[s.small,{marginTop:12}]}>Repeat accuracy is a simple signal from repeated questions, not a formal memory-retention score.</Text></SurfaceCard>
          <SurfaceCard>
            <View style={s.serviceHeading}><Text style={s.cardTitle}>Recent answer history</Text><TouchableOpacity accessibilityRole="button" onPress={() => { setScreen("Services"); checkService("history","/v1/attempts/history?exam_id=rrb_ntpc&limit=20&offset=0"); }}><Text style={s.crossLinkText}>Check API →</Text></TouchableOpacity></View>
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
        {screen === "Revision" && <>
          <PageHeader eyebrow="REVISION WORKSPACE" title="Make weak areas stronger." description="Use recorded performance to choose what to revisit." compact={compactWidth} />
          <SurfaceCard><Text style={s.tag}>CURRENT PRIORITY</Text><Text style={s.cardTitle}>{summary?.weakest_topic?summary.weakest_topic.topic:"Build a reliable baseline"}</Text><Text style={s.body}>{summary?.weakest_topic?`Tracked accuracy: ${summary.weakest_topic.accuracy_pct}% across ${summary.weakest_topic.attempts} attempts. Review worked solutions and practise again after a short gap.`:"Answer verified questions first. Once enough attempts are recorded, this page highlights your lowest-accuracy topic."}</Text><ActionButton label="Start revision practice" onPress={startNewTest} variant="primary" /><ActionButton label="See topic analytics →" onPress={() => setScreen("Progress")} variant="secondary" /></SurfaceCard>
          <SurfaceCard><Text style={s.cardTitle}>Revision routine</Text><Text style={s.body}>1. Re-read solution steps after a mistake.</Text><Text style={s.body}>2. Attempt another verified question without looking.</Text><Text style={s.body}>3. Return after a gap and compare accuracy and time.</Text><Text style={s.small}>This is a study workflow, not a claim that formal retention is already measured.</Text></SurfaceCard><ActionButton label="Go to practice workspace →" onPress={() => setScreen("Practice")} variant="secondary" />
        </>}
        {screen === "Services" && <>
          <PageHeader eyebrow="PROFILE & SUPPORT" title="Your space." description="Manage your learning experience and get help when needed." compact={compactWidth} /><SurfaceCard><Text style={s.cardTitle}>Tayar.ai learner account</Text><Text style={s.body}>Your practice history and progress are linked to your secure sign-in. Your answers remain private to your account.</Text><ActionButton label="Sign out securely" onPress={signOut} variant="danger" /></SurfaceCard>
          {process.env.EXPO_PUBLIC_ACCOUNT_LIFECYCLE_ENABLED === "true" && token && <AccountLifecycle key={sessionEpoch.current} baseUrl={API_BASE_URL} token={token} onAccepted={async receipt => {
            await signOut();
            setAuthMessage("Request received: " + receipt.request_id + ". Status: " + receipt.status + ". This is not confirmation of completed recovery or deletion.");
          }} />}
          <PageHeader eyebrow="SERVICE CENTRE" title="Learning services." description="Check endpoints when something feels stuck." compact={compactWidth} />
          <SurfaceCard><Text style={s.cardTitle}>Backend API</Text><Text style={s.body}>{API_BASE_URL}</Text><Text style={s.small}>Prometheus metrics are restricted to authorized monitoring scrapers and are not exposed in the app.</Text><TouchableOpacity accessibilityRole="button" disabled={serviceCheckLoading} onPress={checkAllServices} style={s.primaryButton}>{serviceCheckLoading?<ActivityIndicator color={C.bg}/>:<Text style={s.primaryButtonText}>Test core service checks</Text>}</TouchableOpacity></SurfaceCard>
          {[
            {key:"health",label:"Liveness",path:"/health",description:"Is the API process responding?"},
            {key:"ready",label:"Readiness",path:"/health/ready",description:"Is the database dependency configured?"},
            {key:"config",label:"App configuration",path:"/v1/config",description:"Which exam and adaptive features are enabled?"},
            {key:"questions",label:"Verified question bank",path:"/v1/questions?exam_id=rrb_ntpc&limit=1&offset=0",description:"Can the signed-in user retrieve published verified questions?"},
            {key:"summary",label:"Analytics summary",path:"/v1/attempts/summary?exam_id=rrb_ntpc",description:"Can the API retrieve this user's exam-specific analytics?"},
            {key:"history",label:"Attempt history",path:"/v1/attempts/history?exam_id=rrb_ntpc&limit=5&offset=0",description:"Can the API retrieve recent saved answers for this user?"},
          ].map(item=>{const result=serviceChecks[item.key];return <SurfaceCard key={item.key}><View style={s.serviceHeading}><Text style={s.cardTitle}>{item.label}</Text><Text style={[s.serviceBadge,{color:result?.status==="online"?C.teal:result?.status==="attention"?C.red:C.muted}]}>{result?.status==="online"?"ONLINE":result?.status==="attention"?"CHECK":result?.status==="checking"?"TESTING":"NOT TESTED"}</Text></View><Text style={s.body}>{item.description}</Text><Text style={s.endpoint}>{item.path}</Text>{result&&<Text style={s.small}>{result.detail}</Text>}<TouchableOpacity accessibilityRole="button" onPress={() => checkService(item.key,item.path)} style={s.secondaryButton}><Text style={s.secondaryButtonText}>Test endpoint ↻</Text></TouchableOpacity></SurfaceCard>})}
          <View style={s.crossLinks}><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Practice")} style={s.crossLink}><Text style={s.crossLinkText}>Back to practice →</Text></TouchableOpacity><TouchableOpacity accessibilityRole="button" onPress={() => setScreen("Progress")} style={s.crossLink}><Text style={s.crossLinkText}>Open analytics →</Text></TouchableOpacity></View>
        </>}
        <Text style={s.footer}>Small steps. Strong preparation. · Tayar.ai</Text>
      </ScreenContainer>
    </Animated.View>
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

function HomeCourseRail({courses,onPractice,onLearn}:{courses:Course[],onPractice:()=>void,onLearn:()=>void}) {
  const fallback = [{id:"rrb_ntpc",title:"RRB NTPC",subtitle:"Quantitative aptitude",description:"Source-verified practice",status:"published" as const,question_count:50,image_key:"study-notes"},{id:"ssc_cgl",title:"SSC CGL",subtitle:"Build your foundation",description:"Verified learning path coming soon",status:"catalogue" as const,question_count:0,image_key:"newspaper"},{id:"ssc_chsl",title:"SSC CHSL",subtitle:"Beginner-friendly path",description:"Verified question bank coming soon",status:"catalogue" as const,question_count:0,image_key:"reasoning"}];
  const visibleCourses = courses.length ? courses : fallback;
  const imageFor = (key:string) => key === "newspaper" ? "https://images.unsplash.com/photo-1504711434969-e33886168f5c?w=640&q=80" : key === "reasoning" ? "https://images.unsplash.com/photo-1509228468518-180dd4864904?w=640&q=80" : "https://images.unsplash.com/photo-1434030216411-0b793f4b4173?w=640&q=80";
  return <FlatList horizontal data={visibleCourses} keyExtractor={course=>course.id} showsHorizontalScrollIndicator={false} contentContainerStyle={s.courseRail} accessibilityLabel="Available courses" renderItem={({item:course})=><TouchableOpacity accessibilityRole="button" accessibilityLabel={`Open ${course.title} course`} onPress={course.status === "published" ? onPractice : onLearn} activeOpacity={0.88} style={s.courseTile}>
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
  const scale = useRef(new Animated.Value(0.94)).current;
  const counter = useRef(new Animated.Value(0)).current;
  const [count,setCount] = useState(0);
  const numeric = /^-?\d+(?:\.\d+)?/.test(value) && value !== "—";
  const suffix = numeric ? value.replace(/^-?\d+(?:\.\d+)?/,"") : "";
  const target = numeric ? Number(value.match(/^-?\d+(?:\.\d+)?/)?.[0]) : 0;
  useEffect(() => {
    Animated.spring(scale,{toValue:1,friction:6,tension:90,useNativeDriver:true}).start();
    if (!numeric) return;
    counter.setValue(0);
    const listener = counter.addListener(({value:current}) => setCount(current));
    Animated.timing(counter,{toValue:target,duration:720,useNativeDriver:false}).start();
    return () => counter.removeListener(listener);
  },[value]);
  return <Animated.View style={[s.metric,{transform:[{scale}]}]}><View style={{width:7,height:7,borderRadius:4,backgroundColor:color,marginBottom:10}}/><Text style={s.metricLabel}>{label}</Text><Text style={s.metricValue}>{numeric ? Math.round(count*10)/10 + suffix : value}</Text></Animated.View>;
}

const s=StyleSheet.create({
  flex:{flex:1},safe:{flex:1,backgroundColor:C.bg},loadingScreen:{flex:1,alignItems:"center",justifyContent:"center",gap:14},
  authPage:{paddingHorizontal:22,paddingTop:24,paddingBottom:24,flexGrow:1,justifyContent:"center"},
  minimalAuth:{width:"100%",maxWidth:420,alignSelf:"center"},
  authDivider:{flexDirection:"row",alignItems:"center",gap:10,marginVertical:16},authDividerLine:{flex:1,height:1,backgroundColor:C.border},authDividerText:{color:C.muted,fontSize:10,fontWeight:"700"},
  googleButton:{alignItems:"center",justifyContent:"center",minHeight:48,borderRadius:12,borderWidth:1,borderColor:C.border,backgroundColor:C.panel2,paddingHorizontal:14},googleButtonText:{color:C.text,fontSize:14,fontWeight:"700"},
  brandBlock:{marginBottom:30},brand:{color:C.text,fontSize:24,fontWeight:"900",letterSpacing:1.3},kicker:{color:C.muted,fontSize:9,letterSpacing:1.2,marginTop:4,fontWeight:"700"},
  authHero:{marginBottom:22},eyebrow:{color:C.teal,fontSize:10,fontWeight:"800",letterSpacing:1.7,marginBottom:10},authTitle:{color:C.text,fontSize:31,lineHeight:37,fontWeight:"800",letterSpacing:-.6,marginBottom:12},
  body:{color:C.muted,fontSize:12,lineHeight:19},
  section:{color:C.text,fontSize:16,fontWeight:"800",marginBottom:14},fieldLabel:{color:C.muted,fontSize:10,fontWeight:"800",letterSpacing:1,marginTop:10,marginBottom:7},
  topicRow:{marginTop:13},topicHeader:{flexDirection:"row",justifyContent:"space-between",alignItems:"center"},topicName:{color:C.text,fontSize:12,fontWeight:"700"},topicAccuracy:{color:C.teal,fontSize:12,fontWeight:"800"},topicTrack:{height:5,borderRadius:8,backgroundColor:"#E2E8F0",marginTop:8,marginBottom:6,overflow:"hidden"},topicFill:{height:5,backgroundColor:C.teal,borderRadius:8},progressRow:{flexDirection:"row",justifyContent:"space-between",alignItems:"center",paddingVertical:11,borderBottomWidth:1,borderBottomColor:C.border},progressValue:{color:C.text,fontSize:13,fontWeight:"800"},
  timerRow:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",marginTop:14,marginBottom:6,padding:12,borderRadius:13,backgroundColor:C.bg,borderWidth:1,borderColor:C.border},timerCaption:{color:C.muted,fontSize:9,fontWeight:"800",letterSpacing:1},timerValue:{color:C.teal,fontSize:23,fontWeight:"900",marginTop:4,fontVariant:["tabular-nums"]},timerReset:{paddingVertical:10,paddingHorizontal:12,borderRadius:10,borderWidth:1,borderColor:C.border},hintButton:{alignSelf:"flex-start",paddingVertical:9,paddingHorizontal:12,borderRadius:10,borderWidth:1,borderColor:C.border,marginTop:4,marginBottom:6},hintButtonText:{color:C.teal,fontSize:12,fontWeight:"800"},hintPanel:{padding:12,borderRadius:12,backgroundColor:C.panel2,marginTop:8,marginBottom:8,gap:6},
  option:{padding:13,borderRadius:12,borderWidth:1,borderColor:C.border,marginTop:9,backgroundColor:C.bg},optionSelected:{borderColor:C.teal,backgroundColor:"#EAF0FF"},optionText:{color:C.muted,fontSize:13,lineHeight:19},optionTextSelected:{color:C.text,fontWeight:"700"},feedback:{borderWidth:1,borderRadius:12,padding:13,marginTop:14,gap:6},feedbackTitle:{fontSize:13,fontWeight:"800",marginBottom:4},
  authMessage:{fontSize:12,lineHeight:18,marginTop:12},primaryButton:{backgroundColor:C.teal,borderRadius:13,paddingVertical:14,alignItems:"center",justifyContent:"center",marginTop:18,minHeight:48},primaryButtonText:{color:C.bg,fontWeight:"900",fontSize:14},dimmed:{opacity:.65},
  modeSwitch:{paddingVertical:15,alignItems:"center"},modeText:{color:C.blue,fontSize:12,fontWeight:"700"},statusRow:{flexDirection:"row",alignItems:"center",marginBottom:16},statusDot:{width:7,height:7,borderRadius:4,marginRight:8},statusText:{color:C.muted,fontSize:11},
  page:{paddingHorizontal:20,paddingTop:18,paddingBottom:30},top:{flexDirection:"row",justifyContent:"space-between",alignItems:"center",minHeight:56,marginBottom:20},
  chipRow:{flexDirection:"row",flexWrap:"wrap",gap:8,marginBottom:24},filterChip:{paddingHorizontal:15,paddingVertical:9,borderRadius:999,borderWidth:1,borderColor:C.border,backgroundColor:C.panel},filterChipActive:{backgroundColor:"#EAF0FF",borderColor:"#9FBBFF"},filterChipText:{color:C.text,fontSize:12,fontWeight:"700"},filterChipTextActive:{color:C.blue},examSectionTitle:{color:C.text,fontSize:18,fontWeight:"900",marginBottom:12},
  avatar:{width:42,height:42,borderRadius:15,backgroundColor:C.panel2,alignItems:"center",justifyContent:"center",borderWidth:1,borderColor:C.border},
  heading:{color:C.text,fontSize:35,lineHeight:40,fontWeight:"800",letterSpacing:-1},sub:{color:C.muted,fontSize:14,marginTop:10,marginBottom:22},
  hero:{backgroundColor:C.panel,borderRadius:22,padding:18,borderWidth:1,borderColor:C.border,marginBottom:26},label:{color:C.muted,fontSize:10,letterSpacing:1.2,fontWeight:"800"},heroTitle:{color:C.text,fontSize:18,fontWeight:"700",marginTop:8},examHero:{backgroundColor:C.panel,borderRadius:22,padding:18,borderWidth:1,borderColor:C.border,marginBottom:24,shadowColor:"#182230",shadowOpacity:.06,shadowRadius:12,shadowOffset:{width:0,height:5},elevation:2},examHeroTop:{flexDirection:"row",alignItems:"center"},examLogo:{width:52,height:52,borderRadius:16,backgroundColor:"#EAF0FF",alignItems:"center",justifyContent:"center"},examLogoText:{color:C.blue,fontSize:12,fontWeight:"900"},examHeroCopy:{flex:1,marginLeft:13},examEyebrow:{color:C.muted,fontSize:10,fontWeight:"800",letterSpacing:1.1},examName:{color:C.text,fontSize:22,fontWeight:"900",marginTop:3},chevron:{color:C.blue,fontSize:24,fontWeight:"700"},examHeroRule:{height:1,backgroundColor:C.border,marginVertical:16},examHeroBottom:{flexDirection:"row",alignItems:"center",justifyContent:"space-between"},heroCta:{backgroundColor:C.teal,borderRadius:14,paddingHorizontal:17,paddingVertical:12},heroCtaText:{color:"#FFFFFF",fontSize:11,fontWeight:"900",letterSpacing:.6},sectionHeader:{flexDirection:"row",alignItems:"center",justifyContent:"space-between",marginBottom:1},seeAll:{color:C.blue,fontSize:12,fontWeight:"800"},
  todayStateCard:{padding:18,borderRadius:20,backgroundColor:C.panel,borderWidth:1,borderColor:C.border,marginBottom:20},todayGoalCard:{padding:18,borderRadius:22,backgroundColor:"#EEF5FF",borderWidth:1,borderColor:"#D7E5FF",marginBottom:20},todayCardHeader:{flexDirection:"row",alignItems:"center",justifyContent:"space-between"},todayEyebrow:{color:C.blue,fontSize:9,fontWeight:"900",letterSpacing:1.1},todayGoalTitle:{color:C.text,fontSize:21,fontWeight:"900",marginTop:7},streakPill:{flexDirection:"row",alignItems:"center",gap:5,paddingHorizontal:10,paddingVertical:7,borderRadius:999,backgroundColor:C.panel},streakGlyph:{color:C.amber,fontSize:14},streakText:{color:C.text,fontSize:10,fontWeight:"800"},goalTrack:{height:9,borderRadius:99,backgroundColor:"#D7E5F5",marginTop:18,overflow:"hidden"},goalFill:{height:9,borderRadius:99,backgroundColor:C.teal},todayGoalDetail:{color:C.muted,fontSize:11,lineHeight:17,marginTop:10},todayContentMeta:{color:C.blue,fontSize:10,fontWeight:"800",marginTop:7},continueCard:{flexDirection:"row",alignItems:"center",gap:12,padding:16,borderRadius:20,backgroundColor:"#EAF0FF",borderWidth:1,borderColor:"#C9DBFF",marginBottom:14},continueIcon:{width:45,height:45,borderRadius:15,backgroundColor:C.teal,alignItems:"center",justifyContent:"center"},continueGlyph:{color:"#FFFFFF",fontSize:15,marginLeft:2},continueCopy:{flex:1},continueEyebrow:{color:C.blue,fontSize:9,fontWeight:"900",letterSpacing:1},continueTitle:{color:C.text,fontSize:16,fontWeight:"900",marginTop:5},continueDetail:{color:C.muted,fontSize:11,lineHeight:16,marginTop:4},continueArrow:{color:C.blue,fontSize:28,fontWeight:"700"},recommendationCard:{flexDirection:"row",alignItems:"center",gap:11,padding:14,borderRadius:18,backgroundColor:C.panel,borderWidth:1,borderColor:C.border,marginBottom:22},recommendationIcon:{width:38,height:38,borderRadius:13,backgroundColor:"#FFF3D6",alignItems:"center",justifyContent:"center"},recommendationGlyph:{color:C.amber,fontSize:20,fontWeight:"900"},recommendationTitle:{color:C.text,fontSize:13,fontWeight:"900",marginTop:5},recommendationDetail:{color:C.muted,fontSize:10,lineHeight:15,marginTop:3},recommendationButton:{paddingHorizontal:11,paddingVertical:9,borderRadius:10,backgroundColor:C.panel2},recommendationButtonText:{color:C.blue,fontSize:11,fontWeight:"900"},todaySkeleton:{gap:12},skeletonLineWide:{width:"62%",height:18,borderRadius:6,backgroundColor:C.panel2},skeletonLine:{width:"42%",height:12,borderRadius:6,backgroundColor:C.panel2},skeletonBlock:{height:48,borderRadius:14,backgroundColor:C.panel2},
  track:{height:6,borderRadius:8,backgroundColor:"#263650",marginTop:20,marginBottom:12,overflow:"hidden"},fill:{height:6,width:"8%",backgroundColor:C.teal},small:{color:C.muted,fontSize:11,lineHeight:16},
  grid:{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",marginBottom:22},metric:{width:"48.2%",minHeight:122,padding:13,borderRadius:17,backgroundColor:C.panel,borderWidth:1,borderColor:C.border,marginBottom:10},
  metricLabel:{color:C.muted,fontSize:9,fontWeight:"800",letterSpacing:.5},metricValue:{color:C.text,fontSize:16,fontWeight:"800",marginTop:9,marginBottom:5},
  cardTitle:{color:C.text,fontSize:15,fontWeight:"800",marginTop:10,marginBottom:8},tag:{color:C.teal,fontSize:9,fontWeight:"900",letterSpacing:1},
  disabled:{borderRadius:12,padding:12,alignItems:"center",backgroundColor:"#202D43",marginTop:18},
  navigation:{flexDirection:"row",flexWrap:"wrap",gap:6,backgroundColor:C.panel,borderRadius:16,borderWidth:1,borderColor:C.border,padding:6,marginBottom:22},navigationItem:{flexGrow:1,paddingVertical:10,paddingHorizontal:9,alignItems:"center",borderRadius:11},navigationActive:{backgroundColor:"#173C3D"},navigationText:{color:C.muted,fontSize:10,fontWeight:"800"},navigationTextActive:{color:C.teal},
  nav:{flexDirection:"row",flexWrap:"wrap",gap:4,backgroundColor:C.panel,borderRadius:16,borderWidth:1,borderColor:C.border,padding:5,marginTop:8,marginBottom:14},navItem:{flexGrow:1,paddingVertical:12,paddingHorizontal:7,alignItems:"center",borderRadius:12},active:{backgroundColor:"#173C3D"},footer:{color:"#61728C",fontSize:10,lineHeight:16,textAlign:"center",marginTop:8},
  historyRow:{paddingVertical:12,borderBottomWidth:1,borderBottomColor:C.border,gap:5},historyResult:{fontSize:9,fontWeight:"900",letterSpacing:1},
  shortcutGrid:{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",marginBottom:22},shortcut:{width:"48.2%",minHeight:116,padding:14,borderRadius:18,backgroundColor:C.panel,borderWidth:1,borderColor:"#D9E1EC",marginBottom:10,justifyContent:"space-between",shadowColor:"#182230",shadowOpacity:.04,shadowRadius:8,shadowOffset:{width:0,height:3},elevation:1},shortcutTop:{flexDirection:"row",alignItems:"center",justifyContent:"space-between"},shortcutIcon:{width:32,height:32,borderRadius:11,backgroundColor:"#EEF3FB",alignItems:"center",justifyContent:"center"},shortcutGlyph:{color:C.blue,fontSize:15,fontWeight:"900"},shortcutArrow:{color:C.blue,fontSize:22,fontWeight:"600"},shortcutTitle:{color:C.text,fontSize:12,fontWeight:"900",marginTop:10},shortcutDetail:{color:C.muted,fontSize:10,lineHeight:15,marginTop:5},courseRail:{paddingRight:8,paddingBottom:8,gap:12},courseTile:{width:228,height:216,borderRadius:20,overflow:"hidden",backgroundColor:C.panel,borderWidth:1,borderColor:"#D9E1EC",shadowColor:"#182230",shadowOpacity:.06,shadowRadius:10,shadowOffset:{width:0,height:4},elevation:2,marginBottom:16},courseImage:{height:106,width:"100%",backgroundColor:"#DDE6F2"},courseImageShade:{position:"absolute",top:0,left:0,right:0,height:106,backgroundColor:"rgba(20,32,48,.16)"},courseBadge:{position:"absolute",top:12,left:12,paddingHorizontal:9,paddingVertical:5,borderRadius:8,backgroundColor:"rgba(255,255,255,.9)"},courseBadgeText:{color:C.blue,fontSize:8,fontWeight:"900",letterSpacing:.7},courseTileBody:{padding:13},courseTileTitle:{color:C.text,fontSize:15,fontWeight:"900"},courseTileDetail:{color:C.muted,fontSize:11,marginTop:4},courseTileMeta:{flexDirection:"row",alignItems:"center",marginTop:12},courseTileMetaIcon:{color:C.teal,fontSize:11,marginRight:5},courseTileMetaText:{color:C.muted,fontSize:10,fontWeight:"700",flex:1},courseTileArrow:{color:C.blue,fontSize:21,fontWeight:"600"},secondaryButton:{borderRadius:12,borderWidth:1,borderColor:C.border,paddingVertical:12,paddingHorizontal:14,alignItems:"center",marginTop:12},secondaryButtonText:{color:C.teal,fontSize:12,fontWeight:"800"},crossLinks:{flexDirection:"row",flexWrap:"wrap",gap:10,marginBottom:18},crossLink:{paddingVertical:9,paddingHorizontal:12,borderRadius:10,backgroundColor:C.panel2},crossLinkText:{color:C.blue,fontSize:11,fontWeight:"800"},serviceHeading:{flexDirection:"row",alignItems:"center",justifyContent:"space-between"},serviceBadge:{fontSize:9,fontWeight:"900",letterSpacing:1},endpoint:{color:C.teal,fontSize:12,fontWeight:"800",marginTop:8}
,
  contentArea:{flex:1},contentScroll:{flex:1},
  bottomBar:{flexDirection:"row",alignItems:"center",justifyContent:"space-around",paddingTop:8,paddingBottom:8,paddingHorizontal:10,backgroundColor:C.panel,borderTopWidth:1,borderTopColor:C.border},tabButton:{flex:1,alignItems:"center",justifyContent:"center",minHeight:54,gap:3},tabIconWrap:{width:40,height:30,borderRadius:12,alignItems:"center",justifyContent:"center"},tabIconActive:{backgroundColor:"#EAF0FF"},tabGlyph:{fontSize:20,color:"#98A2B3",fontWeight:"700"},tabGlyphActive:{color:C.teal},tabLabel:{fontSize:10,color:"#667085",fontWeight:"700"},tabLabelActive:{color:C.teal,fontWeight:"900"},
  brandCopy:{flex:1,paddingRight:16},greeting:{color:C.teal,fontSize:13,fontWeight:"800",marginBottom:8},momentumCard:{flexDirection:"row",alignItems:"center",padding:15,borderRadius:19,backgroundColor:"#EEF5FF",borderWidth:1,borderColor:"#D7E5FF",marginBottom:22,gap:12},momentumIcon:{width:42,height:42,borderRadius:15,backgroundColor:"#DCE9FF",alignItems:"center",justifyContent:"center"},momentumGlyph:{color:C.teal,fontSize:22},momentumCopy:{flex:1},momentumTitle:{color:C.text,fontSize:13,fontWeight:"900",marginBottom:5},momentumText:{color:C.muted,fontSize:11,lineHeight:17},
  learnHero:{padding:19,borderRadius:22,backgroundColor:"#EAF0FF",borderWidth:1,borderColor:"#D7E5FF",marginBottom:24},learnBadge:{alignSelf:"flex-start",backgroundColor:"#D6E4FF",paddingHorizontal:10,paddingVertical:6,borderRadius:8},learnBadgeText:{color:C.blue,fontSize:9,fontWeight:"900",letterSpacing:1},learnHeroTitle:{color:C.text,fontSize:19,fontWeight:"900",marginTop:18,marginBottom:8},learnHeroBody:{color:C.muted,fontSize:12,lineHeight:19},
  courseCard:{flexDirection:"row",alignItems:"center",gap:13,padding:15,borderRadius:18,backgroundColor:C.panel,borderWidth:1,borderColor:C.border,marginBottom:11},courseMuted:{opacity:.78},courseIcon:{width:48,height:48,borderRadius:16,backgroundColor:"#1B4050",alignItems:"center",justifyContent:"center"},courseGlyph:{fontSize:23,color:C.teal},courseIconMuted:{width:48,height:48,borderRadius:16,backgroundColor:C.panel2,alignItems:"center",justifyContent:"center"},courseGlyphMuted:{fontSize:21,color:C.muted},courseCopy:{flex:1},courseTitle:{color:C.text,fontSize:15,fontWeight:"900"},courseDescription:{color:C.muted,fontSize:11,lineHeight:17,marginTop:4},courseMeta:{color:C.teal,fontSize:9,fontWeight:"900",letterSpacing:.6,marginTop:9},comingSoon:{color:C.amber,fontSize:9,fontWeight:"900",letterSpacing:.8,marginTop:9},
  learningStep:{flexDirection:"row",alignItems:"center",gap:12,minHeight:62},stepNumber:{width:34,height:34,borderRadius:12,backgroundColor:"#1B4050",alignItems:"center",justifyContent:"center"},stepNumberText:{color:C.teal,fontSize:11,fontWeight:"900"},stepCopy:{flex:1},stepTitle:{color:C.text,fontSize:12,fontWeight:"800",marginBottom:3},stepConnector:{position:"absolute",left:16,top:48,width:1,height:16,backgroundColor:C.border},
  classroomCard:{padding:19,borderRadius:21,backgroundColor:"#172B3B",borderWidth:1,borderColor:"#2A4B58",marginBottom:18},classroomEyebrow:{color:C.teal,fontSize:9,fontWeight:"900",letterSpacing:1.2},classroomTitle:{color:C.text,fontSize:18,lineHeight:24,fontWeight:"900",marginTop:12,marginBottom:8},classroomBody:{color:"#B5C7D4",fontSize:12,lineHeight:19},classroomPill:{alignSelf:"flex-start",paddingHorizontal:10,paddingVertical:7,borderRadius:9,backgroundColor:"#24424D",marginTop:15},classroomPillText:{color:"#B9E8DE",fontSize:9,fontWeight:"900",letterSpacing:.8},
  progressWelcome:{padding:17,borderRadius:18,backgroundColor:"#172D3D",borderWidth:1,borderColor:"#2A4B58",marginBottom:17},progressWelcomeTitle:{color:C.text,fontSize:14,fontWeight:"900",marginBottom:6},progressWelcomeText:{color:"#B5C7D4",fontSize:11,lineHeight:17},
  revisionBanner:{flexDirection:"row",alignItems:"center",gap:12,padding:15,borderRadius:17,backgroundColor:C.panel2,borderWidth:1,borderColor:C.border,marginBottom:20},revisionIcon:{width:40,height:40,borderRadius:14,backgroundColor:"#23454C",alignItems:"center",justifyContent:"center"},revisionGlyph:{color:C.teal,fontSize:23},revisionTitle:{color:C.text,fontSize:13,fontWeight:"900"},revisionText:{color:C.muted,fontSize:11,marginTop:4},revisionArrow:{color:C.teal,fontSize:26,fontWeight:"700"},
  signOutButton:{alignItems:"center",justifyContent:"center",paddingVertical:13,borderRadius:12,borderWidth:1,borderColor:"#75414B",marginTop:16},signOutText:{color:"#FF9BA3",fontSize:12,fontWeight:"900"}
});
