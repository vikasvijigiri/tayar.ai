import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  BackHandler,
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
import * as Crypto from "expo-crypto";
import type { FirebaseAuthTypes } from "@react-native-firebase/auth";
import { SessionVault, isPermanentFirebaseSessionError } from "./src/auth/session";
import { firebaseAuthErrorMessage, getFirebaseSessionToken, getFirebaseUser, sendFirebasePhoneCode, signInWithGoogle as firebaseGoogleSignIn, signOutFirebase, subscribeToFirebaseUser } from "./src/auth/firebase";
import { apiFetch, DEFAULT_REQUEST_TIMEOUT_MS, sessionAuthenticatedFetch } from "./src/api/client";
import { C, layout, visual, welcomeTheme } from "./src/theme/tokens";
import { BrandMark, MentorBanner, VisualTile, WelcomeArtwork, GradientFill } from "./src/components/PremiumVisuals";
import { s } from "./src/theme/appStyles";
import { ProScreen } from "./src/features/billing/ProScreen";
import { TodayScreen } from "./src/features/home/TodayScreen";
import { LearnScreen } from "./src/features/learn/LearnScreen";
import { RevisionScreen } from "./src/features/revision/RevisionScreen";
import { PracticeScreen } from "./src/features/practice/PracticeScreen";
import { ProgressScreen } from "./src/features/progress/ProgressScreen";
import { ReferenceHeader, ReferenceBanner, reference as refUi } from "./src/components/ReferenceScreen";
import { PageHeader } from "./src/components/PageHeader";
import { SurfaceCard } from "./src/components/SurfaceCard";
import { ActionButton } from "./src/components/ActionButton";
import { FormField } from "./src/components/FormField";
import { MotionProvider, MotionPressable, ScreenArrival } from "./src/components/PremiumMotion";
import { ScreenContainer } from "./src/components/ScreenContainer";
import { SavedPractice } from "./src/components/SavedPractice";
import { AccountLifecycle } from "./src/components/AccountLifecycle";
import { SafeAreaProvider, SafeAreaView as InsetsSafeAreaView, initialWindowMetrics, useSafeAreaInsets } from "react-native-safe-area-context";
import { shouldUseCompactAuthLayout } from "./src/theme/authLayout";
import { WelcomeSignIn, welcomeBackground } from "./src/features/auth/WelcomeSignIn";
import { SignInCelebration } from "./src/features/auth/SignInCelebration";

const API_BASE_URL = (process.env.EXPO_PUBLIC_API_BASE_URL || "https://tayar-ai-api.onrender.com").replace(/\/+$/, "");
// This key is an idempotency identifier, not an authentication secret.
function createIdempotencyKey(): string {
  return Crypto.randomUUID();
}

type ApiStatus = "checking" | "online" | "offline";
type AppScreen = "Today" | "Learn" | "Practice" | "Progress" | "Revision" | "Services" | "Pro";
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
  isFirestoreReadiness,
} from "./src/domain/contracts";

function AppContent() {
  const { width: viewportWidth, height: viewportHeight, fontScale } = useWindowDimensions();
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
  const [resumeSessionId, setResumeSessionId] = useState<string | null>(null);
  const [serviceChecks, setServiceChecks] = useState<Record<string, ServiceCheck>>({});
  const [serviceCheckLoading, setServiceCheckLoading] = useState(false);
  const [apiStatus, setApiStatus] = useState<ApiStatus>("checking");
  const [learnerServicesEnabled, setLearnerServicesEnabled] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const signedIn = token !== null;
  const [learnerEpoch, setLearnerEpoch] = useState(0);
  const tokenRef = useRef<string | null>(null);
  tokenRef.current = token;
  const refreshInFlight = useRef<Promise<{ accessToken: string | null; permanent: boolean }> | null>(null);
  const firebaseOnboardedUid = useRef<string | null>(null);
  const sessionEpoch = useRef(0);
  const sessionVault = useRef(new SessionVault(SecureStore));
  const [sessionLoading, setSessionLoading] = useState(true);
  const [restoreFailed, setRestoreFailed] = useState(false);
  const [restoreRetry, setRestoreRetry] = useState(0);
  const [phone, setPhone] = useState("+91 ");
  const [otp, setOtp] = useState("");
  const [otpSent, setOtpSent] = useState(false);
  const firebaseConfirmation = useRef<FirebaseAuthTypes.ConfirmationResult | null>(null);
  const otpLastSentAt = useRef<{ phone: string; at: number } | null>(null);
  const [authLoading, setAuthLoading] = useState(false);
  const [authMessage, setAuthMessage] = useState("");
  const [authError, setAuthError] = useState(false);
  const [celebrationEpoch, setCelebrationEpoch] = useState<number | null>(null);
  const finishCelebration = useCallback(() => setCelebrationEpoch(null), []);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [questionIndex, setQuestionIndex] = useState(0);
  const [totalQuestionCount, setTotalQuestionCount] = useState(0);
  const [testOffset, setTestOffset] = useState(0);
  const [currentTestSize, setCurrentTestSize] = useState(0);
  const [questionLoading, setQuestionLoading] = useState(false);
  const [questionError, setQuestionError] = useState("");
  const [selectedAnswer, setSelectedAnswer] = useState("");
  const [answerLoading, setAnswerLoading] = useState(false);
  const answerBusy = useRef(false);
  const questionBusy = useRef(false);
  const [feedback, setFeedback] = useState<AnswerFeedback | null>(null);
  const [hint, setHint] = useState("");
  const [hintLoading, setHintLoading] = useState(false);
  const [summary, setSummary] = useState<AttemptSummary | null>(null);
  const [todayHome, setTodayHome] = useState<TodayHome | null>(null);
  const [todayLoading, setTodayLoading] = useState(false);
  const [todayError, setTodayError] = useState("");
  const [courses, setCourses] = useState<Course[]>([]);
  const [catalogueStatus, setCatalogueStatus] = useState<"loading" | "ready" | "error">("loading");
  const [catalogueRetry, setCatalogueRetry] = useState(0);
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

  const observedUid = useRef<string | null>(null);
  const clearLearnerState = useCallback(() => {
    setLearnerEpoch(value => value + 1);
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
    setResumeSessionId(null);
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
    setCelebrationEpoch(null);
    setCourseFilter("All");
    setTodayLoading(false);
    setHistoryLoading(false);
    answerBusy.current = false;
    questionBusy.current = false;
    activeQuestionIdRef.current = null;

  }, []);

  const onboardFirebase = useCallback(async (idToken: string, uid: string, epoch: number) => {
    if (!uid || getFirebaseUser()?.uid !== uid || sessionEpoch.current !== epoch) throw new Error("Sign-in session changed.");
    const response = await apiFetch(API_BASE_URL + "/v1/auth/onboard", {
      method: "POST",
      headers: { Authorization: "Bearer " + idToken, "Content-Type": "application/json" },
      body: "{}",
    }, 15000);
    if (!response.ok) throw new Error("Could not create your learner profile.");
    const data = await response.json().catch(() => ({}));
    if (typeof data.learner_id !== "string") throw new Error("Learner profile response was invalid.");
    if (getFirebaseUser()?.uid !== uid || sessionEpoch.current !== epoch) throw new Error("Sign-in session changed.");
    firebaseOnboardedUid.current = uid;
  }, []);

  // Only learner screens consume the public catalogue. Do not start those
  // network requests while the cold login view or session restore is rendering.
  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    setCatalogueStatus("loading");
    apiFetch(API_BASE_URL + "/v1/courses").then(async response => {
      const data: unknown = await response.json().catch(() => null);
      if (!active) return;
      if (!response.ok || !isCourseCatalog(data)) throw new Error("Catalogue unavailable");
      setCourses(data.courses);
      setCatalogueStatus("ready");
    }).catch(() => {
      if (active) { setCourses([]); setCatalogueStatus("error"); }
    });
    return () => { active = false; };
  }, [signedIn, catalogueRetry]);

  // Firebase persists its native session independently of SecureStore. On
  // relaunch, reconnect it to the stable learner identity before showing data.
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
          observedUid.current = null;
          clearLearnerState();
          setRestoreFailed(false);
          setSessionLoading(false);
        }
        return;
      }
      const uid = user.uid;
      if (observedUid.current !== uid) {
        if (observedUid.current !== null || tokenRef.current !== null) sessionEpoch.current += 1;
        observedUid.current = uid;
        refreshInFlight.current = null;
        firebaseOnboardedUid.current = null;
        tokenRef.current = null;
        clearLearnerState();
        setSessionLoading(true);
      }
      const epoch = sessionEpoch.current;
      try {
        const idToken = await user.getIdToken(false);
        if (!active || getFirebaseUser()?.uid !== uid || epoch !== sessionEpoch.current) return;
        if (!idToken) throw new Error("Firebase token unavailable.");
        if (firebaseOnboardedUid.current !== uid) await onboardFirebase(idToken, uid, epoch);
        // Do not let a slow onboarding request for an old account install its
        // token after the user has switched accounts.
        if (active && getFirebaseUser()?.uid === uid && epoch === sessionEpoch.current) {
          tokenRef.current = idToken; setToken(idToken); setRestoreFailed(false); setAuthError(false); setAuthMessage(""); setSessionLoading(false);
        }
      } catch (error) {
        if (active && getFirebaseUser()?.uid === uid && epoch === sessionEpoch.current) {
          tokenRef.current = null;
          clearLearnerState();
          setSessionLoading(false);
          setRestoreFailed(true);
          setAuthError(true);
          setAuthMessage(isPermanentFirebaseSessionError(error)
            ? "Your saved session is no longer valid. Sign out and sign in again."
            : "Could not reconnect your saved session. Retry when your connection is available.");
        }
      }
    };
    const unsubscribe = subscribeToFirebaseUser(user => { void sync(user); });
    return () => { active = false; unsubscribe(); };
  }, [clearLearnerState, onboardFirebase, restoreRetry]);

  // Service status and learner service flags are only shown after sign-in.
  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    setApiStatus("checking");
    setLearnerServicesEnabled(false);
    const check = async () => {
      try {
        const response = await apiFetch(`${API_BASE_URL}/health`);
        if (!response.ok) throw new Error("API health check failed");
        const data = await response.json();
        if (data.status !== "ok" || data.service !== "tayar-ai-api" || typeof data.version !== "string" || data.version.length === 0) throw new Error("Unexpected health response");
        if (!active) return;
        setApiStatus("online");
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
  }, [signedIn]);




  const sendOtp = async () => {
    const phoneDigits = phone.replace(/\D/g, "");
    const nationalNumber = phoneDigits.length === 12 && phoneDigits.startsWith("91") ? phoneDigits.slice(2) : phoneDigits;
    const normalizedPhone = `+91${nationalNumber}`;
    if (!/^[6-9]\d{9}$/.test(nationalNumber)) { setAuthError(true); setAuthMessage("Enter your 10-digit Indian mobile number."); return; }
    const lastSent = otpLastSentAt.current;
    const waitMs = lastSent?.phone === normalizedPhone ? 30000 - (Date.now() - lastSent.at) : 0;
    if (waitMs > 0) { setAuthError(true); setAuthMessage("Wait " + Math.ceil(waitMs / 1000) + "s before requesting another code."); return; }
    setAuthMessage(""); setAuthError(false); setAuthLoading(true);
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
    try { if (!firebaseConfirmation.current) throw new Error("Request a new code first."); const result = await firebaseConfirmation.current.confirm(normalizedOtp); if (!result) throw new Error("Firebase did not return a signed-in user."); const idToken = await result.user.getIdToken(true); await onboardFirebase(idToken, result.user.uid, epoch); if (epoch !== sessionEpoch.current || getFirebaseUser()?.uid !== result.user.uid) return; setToken(idToken); tokenRef.current = idToken; setCelebrationEpoch(epoch); setAuthMessage("Signed in with Firebase."); setAuthError(false); setOtp(""); firebaseConfirmation.current = null; }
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
      await onboardFirebase(firebaseToken, firebaseUser.user.uid, epoch); if (epoch !== sessionEpoch.current || getFirebaseUser()?.uid !== firebaseUser.user.uid) return; setToken(firebaseToken); tokenRef.current = firebaseToken; setCelebrationEpoch(epoch); setAuthMessage("Signed in with Google."); setAuthError(false); return;

    } catch (error) { setAuthError(true); setAuthMessage(firebaseAuthErrorMessage(error, "Google sign-in failed.")); }
    finally { setAuthLoading(false); }
  };

  const signOut = useCallback(async () => {
    sessionEpoch.current += 1;
    const epoch = sessionEpoch.current;
    refreshInFlight.current = null;
    tokenRef.current = null;
    // Queue cleanup immediately, before any provider I/O or a new sign-in.
    const cleanupPending = Promise.allSettled([
      signOutFirebase(),
      sessionVault.current.clear(),
      // Remove an obsolete verifier from upgrades of legacy browser-OAuth builds.
      SecureStore.deleteItemAsync("tayar_oauth_verifier"),
    ]);
    clearLearnerState();
    setSessionLoading(true);
    const cleanup = await cleanupPending;
    if (epoch !== sessionEpoch.current) return;
    setSessionLoading(false);
    setRestoreFailed(cleanup[0].status === "rejected" && getFirebaseUser() !== null);
    setAuthError(cleanup.some((result) => result.status === "rejected"));
    setAuthMessage(cleanup.some((result) => result.status === "rejected")
      ? "Secure sign-out did not finish. Retry sign-out before switching accounts."
      : "");
  }, [clearLearnerState]);

  const refreshSession = useCallback(async (): Promise<{ accessToken: string | null; permanent: boolean }> => {
    if (refreshInFlight.current) return refreshInFlight.current;
    const epoch = sessionEpoch.current;
    const uid = getFirebaseUser()?.uid;
    const pending = (async () => {
      if (!uid) return { accessToken: null, permanent: true };
      let firebaseToken: string | null;
      try {
        firebaseToken = await getFirebaseSessionToken(true);
      } catch (error) {
        if (epoch !== sessionEpoch.current || getFirebaseUser()?.uid !== uid) return { accessToken: null, permanent: false };
        return { accessToken: null, permanent: isPermanentFirebaseSessionError(error) };
      }
      if (epoch !== sessionEpoch.current || getFirebaseUser()?.uid !== uid) return { accessToken: null, permanent: false };
      if (firebaseToken) {
        // Keep the in-memory bearer synchronized with Firebase's rotated token;
        // otherwise every request would retry with an already-expired token.
        if (epoch === sessionEpoch.current) { tokenRef.current = firebaseToken; setToken(firebaseToken); }
        return { accessToken: firebaseToken, permanent: false };
      }
      return { accessToken: null, permanent: false };
    })();
    refreshInFlight.current = pending;
    try {
      return await pending;
    } finally {
      if (refreshInFlight.current === pending) refreshInFlight.current = null;
    }
  }, []);

  const authenticatedFetch = useCallback(async (
    url: string,
    init: Parameters<typeof fetch>[1] = {},
    timeoutMs = DEFAULT_REQUEST_TIMEOUT_MS,
  ): Promise<Response> => {
    return sessionAuthenticatedFetch(url, init, timeoutMs, {
      currentEpoch: () => sessionEpoch.current,
      currentToken: () => tokenRef.current,
      refreshSession,
      signOut,
    });
  }, [refreshSession, signOut]);

  useEffect(() => {
    if (!token || screen === "Today") return;
    const subscription = BackHandler.addEventListener("hardwareBackPress", () => { setScreen("Today"); return true; });
    return () => subscription.remove();
  }, [screen, token]);

  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    const epoch = sessionEpoch.current;
    const current = () => active && epoch === sessionEpoch.current;
    const loadQuestions = async () => {
      setQuestionLoading(true);
      setQuestionError("");
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/questions?exam_id=rrb_ntpc&limit=10&offset=0", {});
        const data: unknown = await response.json().catch(() => null);
        if (!response.ok) throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Unable to load verified questions.");
        if (!isQuestionPage(data)) throw new Error("Question API returned an invalid payload or incomplete source attribution.");
        if (current()) {
          setQuestions(data.questions);
          setQuestionIndex(0);
          setTestOffset(0);
          setCurrentTestSize(data.questions.length);
          setTotalQuestionCount(data.total_count);
          setQuestionStrategy(data.strategy);
          setFocusTopic(data.focus_topic);
        }
      } catch (error) {
        if (current()) setQuestionError(error instanceof Error ? error.message : "Unable to load verified questions.");
      } finally {
        if (current()) setQuestionLoading(false);
      }
    };
    loadQuestions();
    return () => { active = false; };
  }, [signedIn, learnerEpoch, authenticatedFetch]);

  useEffect(() => {
    if (!signedIn) { setTodayHome(null); setTodayError(""); return; }
    let active = true;
    const epoch = sessionEpoch.current;
    const current = () => active && epoch === sessionEpoch.current;
    const loadToday = async () => {
      setTodayLoading(true);
      setTodayError("");
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/today?exam_id=rrb_ntpc", {});
        const data: unknown = await response.json().catch(() => null);
        if (!response.ok) throw new Error(isRecord(data) && typeof data.detail === "string" ? data.detail : "Today’s plan is temporarily unavailable.");
        if (!isTodayHome(data)) throw new Error("Today API returned an invalid plan.");
        if (current()) setTodayHome(data);
      } catch (error) {
        if (current()) setTodayError(error instanceof Error ? error.message : "Today’s plan is temporarily unavailable.");
      } finally {
        if (current()) setTodayLoading(false);
      }
    };
    loadToday();
    return () => { active = false; };
  }, [signedIn, learnerEpoch, authenticatedFetch, todayRetry]);

  useEffect(() => {
    if (!signedIn) return;
    let active = true;
    const epoch = sessionEpoch.current;
    const current = () => active && epoch === sessionEpoch.current;
    const loadSummary = async () => {
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/attempts/summary", {});
        if (!response.ok) throw new Error("Attempt summary is not available yet.");
        const data: unknown = await response.json().catch(() => null);
        if (!isAttemptSummary(data)) throw new Error("Analytics API returned an invalid summary payload.");
        if (current()) setSummary(data);
      } catch {
        if (current()) setSummary(null);
      }
    };
    loadSummary();
    return () => { active = false; };
  }, [signedIn, learnerEpoch, authenticatedFetch]);

  useEffect(() => {
    if (!signedIn) { setAttemptHistory([]); return; }
    if (screen !== "Progress") return;
    let active = true;
    const epoch = sessionEpoch.current;
    const current = () => active && epoch === sessionEpoch.current;
    const loadHistory = async () => {
      setHistoryLoading(true);
      try {
        const response = await authenticatedFetch(API_BASE_URL + "/v1/attempts/history?exam_id=rrb_ntpc&limit=20&offset=0", {});
        if (!response.ok) throw new Error("Attempt history is not available.");
        const data: unknown = await response.json().catch(() => null);
        if (!isAttemptHistory(data)) throw new Error("History API returned an invalid payload.");
        if (current()) setAttemptHistory(data.attempts);
      } catch {
        if (current()) setAttemptHistory([]);
      } finally {
        if (current()) setHistoryLoading(false);
      }
    };
    loadHistory();
    return () => { active = false; };
  }, [signedIn, learnerEpoch, authenticatedFetch, screen]);

  useEffect(() => {
    sessionDeadline.current = null;
    setRemainingSeconds(480);
  }, [signedIn, learnerEpoch]);

  useEffect(() => {
    if (!signedIn || questions.length === 0 || screen !== "Practice") return;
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
  }, [signedIn, learnerEpoch, questions.length, screen]);

  useEffect(() => {
    hintRequestId.current += 1;
    setSelectedAnswer("");
    setFeedback(null);
    setHint("");
    setHintLoading(false);
    questionStartedAt.current = Date.now();
  }, [questionIndex]);


  if (sessionLoading) {
    return <SafeAreaView style={s.safe}><StatusBar barStyle="dark-content" backgroundColor={C.bg}/><View style={s.loadingScreen}><ActivityIndicator color={C.teal} size="large"/><Text style={s.statusText}>Preparing your secure session…</Text></View></SafeAreaView>;
  }

  const compactAuth = otpSent || shouldUseCompactAuthLayout(viewportWidth, viewportHeight, insets.top, insets.bottom, fontScale);
  const welcome = !otpSent && !restoreFailed;
  if (!token) {
    return (
      <InsetsSafeAreaView style={[s.safe, welcome && {backgroundColor: welcomeBackground}]} edges={["top","bottom","left","right"]}>
        <StatusBar barStyle="dark-content" backgroundColor={welcome ? welcomeBackground : C.bg}/>
        <KeyboardAvoidingView style={s.flex} behavior={Platform.OS === "ios" ? "padding" : undefined}>
          <ScreenContainer contentContainerStyle={welcome ? {flexGrow: 1, justifyContent: "flex-start", backgroundColor: welcomeBackground} : [s.authPage,{paddingHorizontal:pageGutter,paddingTop:18,paddingBottom:24,justifyContent:compactAuth?"flex-start":"center",width:"100%",maxWidth:layout.comfortableReadingWidth,alignSelf:"center"}]} keyboardShouldPersistTaps="handled">
            {welcome ? <WelcomeSignIn availableHeight={viewportHeight-insets.top-insets.bottom} phone={phone.replace(/^\+91\s*/, "")} onPhoneChange={digits => setPhone(`+91 ${digits}`)} onContinue={sendOtp} onGoogle={signInWithGoogle} busy={authLoading} message={authMessage} error={authError}/> : <View style={s.minimalAuth}>
              <BrandMark />
              <WelcomeArtwork compact={compactAuth}/>
              <SurfaceCard>
                {restoreFailed ? <>
                  <Text accessibilityRole="header" style={s.cardTitle}>Reconnect your saved session</Text>
                  <ActionButton label="Retry connection" onPress={() => { setSessionLoading(true); setRestoreFailed(false); setRestoreRetry(value => value + 1); }}/>
                  <ActionButton label="Sign out securely" variant="secondary" onPress={signOut}/>
                </> : <>
                  <FormField value={otp} onChangeText={(value) => setOtp(value.replace(/\D/g, "").slice(0,10))} placeholder="SMS code" keyboardType="number-pad" textContentType="oneTimeCode" accessibilityLabel="SMS verification code" testID="auth-otp" editable={!authLoading} onSubmitEditing={verifyOtp} returnKeyType="done"/>
                  <TouchableOpacity onPress={verifyOtp} disabled={authLoading} accessibilityRole="button" accessibilityLabel="Verify" accessibilityState={{disabled:authLoading,busy:authLoading}} style={[s.primaryButton,authLoading&&s.dimmed]}><GradientFill/>{authLoading ? <ActivityIndicator color={C.bg}/> : <Text style={s.primaryButtonText}>Verify</Text>}</TouchableOpacity>
                  <TouchableOpacity onPress={sendOtp} disabled={authLoading} style={s.modeSwitch} accessibilityRole="button"><Text style={s.modeText}>Resend code</Text></TouchableOpacity>
                  <TouchableOpacity accessibilityRole="button" onPress={() => {setOtpSent(false);setOtp("");setAuthMessage("");setAuthError(false);}} style={s.modeSwitch}><Text style={s.modeText}>Change number</Text></TouchableOpacity>
                <View style={s.authDivider}><View style={s.authDividerLine}/><Text style={s.authDividerText}>OR</Text><View style={s.authDividerLine}/></View>
                <TouchableOpacity onPress={signInWithGoogle} disabled={authLoading} accessibilityRole="button" accessibilityLabel="Continue with Google" accessibilityState={{disabled:authLoading,busy:authLoading}} style={[s.googleButton,authLoading&&s.dimmed]}><Text style={s.googleButtonText}>Continue with Google</Text></TouchableOpacity>
                </>}
                {authMessage !== "" && <Text accessibilityRole="alert" style={[s.authMessage,{color:authError?C.red:C.teal}]}>{authMessage}</Text>}
              </SurfaceCard>
            </View>}
          </ScreenContainer>
        </KeyboardAvoidingView>
      </InsetsSafeAreaView>
    );
  }

  const submitAnswer = async () => {
    const question = questions[questionIndex];
    if (!question || !selectedAnswer || !token || feedback || answerBusy.current || questionBusy.current) return;
    if (remainingSeconds <= 0 && !answerRequestKeys.current.has(question.id)) {
      setQuestionError("This 8-minute practice set has ended. Restart the set to continue.");
      return;
    }
    const requestEpoch = sessionEpoch.current;
    answerBusy.current = true;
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
      if (requestEpoch !== sessionEpoch.current || activeQuestionIdRef.current !== question.id) return;
      answerRequestKeys.current.delete(question.id);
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
        // Keep saved answer feedback; surface a safe retry hint without exposing errors.
        if (requestEpoch === sessionEpoch.current) setTodayRetry(v => v + 1);
      }
    } catch (error) {
      if (requestEpoch === sessionEpoch.current && activeQuestionIdRef.current === question.id) {
        setQuestionError(error instanceof Error ? error.message : "Unable to submit this answer.");
      }
    } finally {
      if (requestEpoch === sessionEpoch.current) { answerBusy.current = false; setAnswerLoading(false); }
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
    if (questionLoading || questionBusy.current || answerBusy.current) return;
    if (remainingSeconds <= 0) {
      setQuestionError("This 8-minute practice set has ended. Restart the set to continue.");
      return;
    }
    if (totalQuestionCount <= 0 || questions.length >= totalQuestionCount) {
      setQuestionError("You've reached the end of the currently published verified questions in this set.");
      return;
    }
    const requestEpoch = sessionEpoch.current;
    questionBusy.current = true;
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
      if (requestEpoch === sessionEpoch.current) { questionBusy.current = false; setQuestionLoading(false); }
    }
  };

  const startNewTest = async () => {
    if (!token || questionLoading || answerLoading || questionBusy.current || answerBusy.current) return;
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
    questionBusy.current = true;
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
    finally { if (requestEpoch === sessionEpoch.current) { questionBusy.current = false; setQuestionLoading(false); } }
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
        const payload: unknown = await response.json().catch(() => null);
        const body = isRecord(payload) ? payload : {};
        const dependencies = isRecord(body.dependencies) ? body.dependencies : {};
        if (key === "health") {
          healthy = body?.status === "ok" && body?.service === "tayar-ai-api";
          detail = healthy ? "HTTP 200 · liveness payload validated" : "HTTP 200 · unexpected liveness payload";
        } else if (key === "ready") {
          healthy = isFirestoreReadiness(body);
          detail = healthy
            ? dependencies.ai_provider_configured === false
              ? "HTTP 200 · database ready; no AI provider configured"
              : "HTTP 200 · database readiness payload validated"
            : "HTTP 200 · readiness contract failed or dependencies are not ready";
        } else if (key === "config") {
          const exams = body?.supported_exams;
          const metrics = body?.adaptive_metrics;
          healthy = Array.isArray(exams) && exams.some((exam: unknown) => isRecord(exam) && exam.id === "rrb_ntpc")
            && Array.isArray(metrics) && metrics.length > 0
            && body?.data_backend === "firestore";
          detail = healthy ? "HTTP 200 · exam, adaptive metrics and auth configuration validated" : "HTTP 200 · required exam or auth configuration is missing";
        } else if (key === "questions") {
          const questions = body?.questions;
          healthy = body?.exam_id === "rrb_ntpc" && Array.isArray(questions) && questions.length === 1
            && typeof body.total_count === "number" && Number.isInteger(body.total_count) && body.total_count >= 1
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
            && attempts.every((attempt: unknown) => isRecord(attempt) && typeof attempt.question_text === "string"
              && typeof attempt?.is_correct === "boolean" && !("answer_key" in attempt));
          detail = healthy ? `HTTP 200 · history schema validated (${Array.isArray(attempts) ? attempts.length : 0} rows)` : "HTTP 200 · history payload or answer-key protection failed";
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

  const referenceTabs=fontScale<=1.05&&viewportWidth>=360;
  const todayCompactNav=(screen==="Today"||screen==="Practice"||screen==="Progress"||screen==="Revision"||screen==="Services")&&referenceTabs;
  const todayNavArt:Partial<Record<AppScreen,number>>={Today:require("./src/features/home/assets/nav-today.png"),Learn:require("./src/features/home/assets/nav-learn.png"),Practice:require("./src/features/home/assets/nav-practice.png"),Progress:require("./src/features/home/assets/nav-progress.png"),Services:require("./src/features/home/assets/nav-profile.png")};
  const timerLabel = `${Math.floor(remainingSeconds / 60)}:${String(remainingSeconds % 60).padStart(2, "0")}`;
  const lastFiveAccuracy = summary?.last_5_accuracy_pct == null ? "—" : String(summary.last_5_accuracy_pct) + "%";
  const overallAccuracy = summary?.overall_accuracy_pct == null ? "—" : String(summary.overall_accuracy_pct) + "%";
  return (
    <SafeAreaView style={s.safe}>
      <StatusBar barStyle="dark-content" backgroundColor={C.bg}/>
      <View style={{flex:1}}>
      <ScreenArrival key={screen}><ScreenContainer key={screen} scrollResetKey={screen==="Practice"?`Practice-${Boolean(feedback)}`:undefined} style={[s.contentScroll,{backgroundColor:welcomeTheme.canvas}]} contentContainerStyle={[s.page,{paddingHorizontal:Math.max(10,pageGutter-10),paddingTop:Platform.OS==="android"?Math.max(insets.top,statusBarInset):4,width:"100%",maxWidth:contentMaxWidth,alignSelf:"center"}]} keyboardShouldPersistTaps="handled">
        {screen !== "Today" && screen !== "Learn" && apiStatus!=="online" && <ServiceStatus status={apiStatus}/>}
                {screen === "Today" && <TodayScreen displayName={getFirebaseUser()?.displayName} serviceStatus={apiStatus} onProfile={()=>setScreen("Services")} compactWidth={compactWidth} todayHome={todayHome} todayLoading={todayLoading} todayError={todayError} hasQuestions={questions.length>0} courses={courses} catalogueStatus={catalogueStatus} onCatalogueRetry={()=>setCatalogueRetry(v=>v+1)} overallAccuracy={overallAccuracy} lastFiveAccuracy={lastFiveAccuracy} primaryLabel={learnerServicesEnabled && todayHome?.primary_action.session_id ? "Resume saved practice" : "Open practice"} onPractice={() => { setResumeSessionId(learnerServicesEnabled ? todayHome?.primary_action.session_id ?? null : null); setScreen("Practice"); }} onRetry={() => setTodayRetry(v => v + 1)} onProgress={() => setScreen("Progress")} onRevision={() => setScreen("Revision")} onLearn={() => setScreen("Learn")} onCourse={course => { if (course.id === "rrb_ntpc" && course.status === "published") setScreen("Practice"); else { setCourseFilter(course.id.startsWith("ssc_") ? "SSC" : "All"); setScreen("Learn"); } }} />}
        {screen === "Learn" && <LearnScreen onRevision={()=>setScreen("Revision")} onProgress={()=>setScreen("Progress")} displayName={getFirebaseUser()?.displayName} serviceStatus={apiStatus} onProfile={()=>setScreen("Services")} courses={courses} catalogueStatus={catalogueStatus} onCatalogueRetry={()=>setCatalogueRetry(v=>v+1)} courseFilter={courseFilter} onFilter={setCourseFilter} onPractice={() => setScreen("Practice")} compactWidth={compactWidth} />}
        {screen === "Practice" && <PracticeScreen onBack={()=>setScreen("Today")} savedPractice={learnerServicesEnabled ? <SavedPractice key={sessionEpoch.current} baseUrl={API_BASE_URL} fetcher={authenticatedFetch} initialSessionId={resumeSessionId} /> : null} compactWidth={compactWidth} questions={questions} questionIndex={questionIndex} questionStrategy={questionStrategy} focusTopic={focusTopic} remainingSeconds={remainingSeconds} timerLabel={timerLabel} questionLoading={questionLoading} questionError={questionError} selectedAnswer={selectedAnswer} answerLoading={answerLoading} feedback={feedback} hint={hint} hintLoading={hintLoading} pendingAnswer={answerRequestKeys.current.has(questions[questionIndex]?.id ?? "")} onRestart={startNewTest} onHint={requestHint} onSelect={setSelectedAnswer} onSubmit={submitAnswer} onNext={() => setQuestionIndex(i=>Math.min(i+1,questions.length-1))} onLoadMore={loadMoreQuestions} onProgress={() => setScreen("Progress")} onRevision={() => setScreen("Revision")} />}
        {screen === "Progress" && <ProgressScreen compactWidth={compactWidth} summary={summary} overallAccuracy={overallAccuracy} lastFiveAccuracy={lastFiveAccuracy} historyLoading={historyLoading} attemptHistory={attemptHistory} streakDays={todayHome?.goal.streak_days??null} onPractice={() => setScreen("Practice")} onRevision={() => setScreen("Revision")} />}
        {screen === "Revision" && <RevisionScreen onBack={()=>setScreen("Today")} summary={summary} learnerServicesEnabled={learnerServicesEnabled} compactWidth={compactWidth} onPractice={() => setScreen("Practice")} onProgress={() => setScreen("Progress")} />}
        {screen === "Pro" && <ProScreen onBack={()=>setScreen("Services")}/>}
        {screen === "Services" && <>
          <ReferenceHeader title="My Profile" description="Manage your account, learning preferences and support."/>
          <View testID="profile-design-10" style={[refUi.card,refUi.row]}><View style={{width:64,height:64,borderRadius:32,alignItems:"center",justifyContent:"center",backgroundColor:welcomeTheme.lilac}}><Text style={{fontSize:30,fontWeight:"900",color:welcomeTheme.accent}}>{getFirebaseUser()?.displayName?.trim().charAt(0).toUpperCase()||"♙"}</Text></View><View style={{flex:1}}><Text style={refUi.heading}>{getFirebaseUser()?.displayName||"Tayar.ai learner account"}</Text><Text style={refUi.small}>Verified sign-in</Text><View style={{flexDirection:"row",flexWrap:"wrap",gap:5,marginTop:6}}><View style={{flexGrow:1,backgroundColor:"#F0E8FC",borderRadius:9,padding:6}}><Text style={refUi.small}>Target exam</Text><Text style={refUi.heading}>RRB NTPC</Text></View><View style={{flexGrow:1,backgroundColor:"#FFF0E2",borderRadius:9,padding:6}}><Text style={refUi.small}>Learning streak</Text><Text style={refUi.heading}>{todayHome?`${todayHome.goal.streak_days} days`:"—"}</Text></View></View></View></View>
          <ReferenceBanner title="Your learning space" description="Revisit saved questions, progress and account options." action="Open revision →" onPress={()=>setScreen("Revision")}/>
          <View style={{flexDirection:"row",flexWrap:"wrap",justifyContent:"space-between",gap:6}}>
          {[
           {title:"Saved practice",detail:"Resume your learning",icon:"▤",tone:"#F0E8FC",action:()=>setScreen("Practice")},
           {title:"Learning progress",detail:"Track your saved analytics",icon:"▥",tone:"#E7F2FF",action:()=>setScreen("Progress")},
           {title:"Revision",detail:"Review weak topics",icon:"↻",tone:"#E5F7EE",action:()=>setScreen("Revision")},
           {title:"View membership",detail:"Tayar Pro · planned options",icon:"★",tone:"#FFF0DF",action:()=>setScreen("Pro"),label:"View membership"},
           {title:"Explore courses",detail:"Find your exam course",icon:"▦",tone:"#E9E6FC",action:()=>setScreen("Learn")},
           {title:"Sign out",detail:"Safely sign out of your account",icon:"↪",tone:"#FCE5EB",action:signOut,label:"Sign out securely"},
          ].map(item=><TouchableOpacity key={item.title} accessibilityRole="button" accessibilityLabel={item.label||item.title} onPress={item.action} style={[refUi.card,{width:fontScale<=1.2&&viewportWidth>=350?"48.5%":"100%",marginBottom:0,minHeight:68,flexDirection:"row",alignItems:"center",gap:7}]}><View style={{width:36,height:36,borderRadius:10,backgroundColor:item.tone,alignItems:"center",justifyContent:"center"}}><Text style={{color:welcomeTheme.accent,fontSize:21,fontWeight:"800"}}>{item.icon}</Text></View><View style={{flex:1}}><Text style={refUi.heading}>{item.title}</Text><Text style={refUi.small}>{item.detail}</Text></View><Text style={refUi.link}>›</Text></TouchableOpacity>)}</View>
          <Text style={[refUi.small,{marginVertical:8}]}>Your practice history and progress are linked to your secure sign-in. Your answers remain private to your account.</Text>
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
        {screen!=="Today"&&screen!=="Learn"&&<Text style={s.footer}>Small steps. Strong preparation. · Tayar.ai</Text>}
      </ScreenContainer></ScreenArrival>
    </View>
      {screen!=="Pro"&&<View style={[s.bottomBar,{paddingBottom:todayCompactNav?Math.max(insets.bottom,0):Math.max(12,insets.bottom,Math.round(8*fontScale)),paddingHorizontal:compactWidth?4:10,...((todayCompactNav||screen==="Learn")&&fontScale<=1.05?{paddingTop:todayCompactNav?0:3,backgroundColor:welcomeTheme.surface}:{})}]}>{([{key:"Today",label:"Today",glyph:"⌂"},{key:"Learn",label:"Learn",glyph:"▤"},{key:"Practice",label:"Practice",glyph:"◎"},{key:"Progress",label:"Progress",glyph:"▥"},{key:"Services",label:"Profile",glyph:"♙"}] as {key:AppScreen;label:string;glyph:string}[]).map(item=><MotionPressable nativeAndroidFeedback key={item.key} accessibilityRole="button" accessibilityLabel={item.label} accessibilityState={{selected:screen===item.key}} onPress={()=>setScreen(item.key)} style={[s.tabButton,{minWidth:layout.minimumTouchTarget,minHeight:(todayCompactNav||screen==="Learn")&&fontScale<=1.05?layout.minimumTouchTarget:layout.minimumTabHeight}]}><View style={referenceTabs?[s.tabInner,screen===item.key&&s.tabInnerActive,todayCompactNav&&{minWidth:screen===item.key?70:48,paddingVertical:0,gap:1,borderRadius:16,transform:[{translateY:3}]}]:{alignItems:"center",justifyContent:"center",gap:3}}><View style={[s.tabIconWrap,todayCompactNav&&{height:24},screen===item.key&&!referenceTabs&&s.tabIconActive]}>{todayCompactNav?<Image source={todayNavArt[item.key]} accessible={false} fadeDuration={0} resizeMode="contain" style={{width:20,height:20,tintColor:screen===item.key?welcomeTheme.accent:welcomeTheme.ink}}/>:<Text style={[s.tabGlyph,referenceTabs&&s.tabGlyphReference,screen===item.key&&s.tabGlyphActive]}>{item.glyph}</Text>}</View><Text style={[s.tabLabel,referenceTabs&&s.tabLabelReference,screen===item.key&&s.tabLabelActive]}>{item.label}</Text></View></MotionPressable>)}</View>}
      {celebrationEpoch !== null && celebrationEpoch === sessionEpoch.current && <SignInCelebration key={celebrationEpoch} onComplete={finishCelebration}/>}
    </SafeAreaView>
  );
}

export default function App() {
  return <SafeAreaProvider initialMetrics={initialWindowMetrics}><MotionProvider><AppContent /></MotionProvider></SafeAreaProvider>;
}

function ServiceStatus({status}:{status:ApiStatus}) {
  return <View style={s.statusRow}><View style={[s.statusDot,{backgroundColor:status==="online"?C.teal:status==="offline"?C.red:C.amber}]}/><Text style={s.statusText}>{status==="online"?"Learning services connected":status==="offline"?"Service unavailable · retry later":"Connecting to learning services…"}</Text></View>;
}


