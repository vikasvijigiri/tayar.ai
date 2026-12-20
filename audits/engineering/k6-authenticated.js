// Real learner workload against the dedicated disposable Firebase emulators.
// Deliberately no URL flag, cloud credentials, or external requests.
import http from "k6/http";
import { check, fail, sleep } from "k6";
import { Counter, Trend } from "k6/metrics";

const API = "http://127.0.0.1:8178";
const AUTH = "http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo-key";
const PROJECT = "demo-tayar-perf";
const QUESTION = "f4b00000-0000-4000-8000-000000000001";
const VUS = 2;
const ITERATIONS = 6;
const completed = new Counter("learner_journeys_completed");
const journeyDuration = new Trend("learner_journey_ms", true);

export const options = {
  scenarios: {
    learner_journey: { executor: "per-vu-iterations", vus: VUS, iterations: ITERATIONS, maxDuration: "4m" },
  },
  setupTimeout: "60s",
  maxRedirects: 0,
  thresholds: {
    checks: ["rate==1"],
    http_req_failed: ["rate==0"],
    "http_req_duration{phase:workload}": ["p(95)<2000", "p(99)<4000"],
    learner_journey_ms: ["p(95)<12000"],
    learner_journeys_completed: [`count==${VUS * ITERATIONS}`],
  },
  // The report contains metric names, not URLs, bearer tokens or learner IDs.
  systemTags: ["status", "method", "name", "scenario", "expected_response", "check"],
};

function requireCheck(condition, name) {
  if (!check(condition, { [name]: value => Boolean(value) })) fail(`Contract failed: ${name}`);
}

function body(response) {
  try { return response.json(); } catch (_) { fail("Contract failed: JSON response required"); }
}

function params(name, token, phase, status, key) {
  const headers = { "Content-Type": "application/json", Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (key) headers["Idempotency-Key"] = key;
  return { headers, tags: { name, phase }, redirects: 0, timeout: "10s", responseCallback: http.expectedStatuses(status) };
}

function get(path, name, token, status=200, phase="workload") {
  const response = http.get(`${API}${path}`, params(name, token, phase, status));
  requireCheck(response.status === status, `${name}: HTTP ${status}`);
  return body(response);
}

function post(path, name, token, payload, status=200, key, phase="workload") {
  const response = http.post(`${API}${path}`, JSON.stringify(payload), params(name, token, phase, status, key));
  requireCheck(response.status === status, `${name}: HTTP ${status}`);
  return body(response);
}

function uid(vu, iteration, kind) {
  // Unique, deterministic UUID per learner, iteration and write type in fresh emulator.
  return `d1000000-0000-4000-8000-${String(vu).padStart(2,"0")}${String(iteration).padStart(8,"0")}${kind}0`;
}

function noAnswerLeak(questions) {
  return Array.isArray(questions) && questions.length === 1 && questions.every(q =>
    q && q.id === QUESTION && Array.isArray(q.options) && q.options.length === 4 &&
    Object.keys(q).every(k => ["id", "exam_id", "topic_id", "question_text", "options", "source_document", "source_page", "difficulty", "syllabus_weight"].includes(k)));
}

export function setup() {
  // Guard against accidental manual use or a process other than the designated QA service.
  if (__ENV.QA_PERF_LOCAL_ONLY !== "1") fail("Explicit loopback-only performance harness required");
  const readiness = get("/health/ready", "ready", null, 200, "setup");
  requireCheck(readiness.status === "ready", "isolated Firestore ready");
  const config = get("/v1/config", "config", null, 200, "setup");
  requireCheck(config.firebase_project_id === PROJECT && config.data_backend === "firestore" && config.learner_services_enabled === true,
    "exact demo project and learner API");
  const users = [];
  for (let index=0; index < VUS; index++) {
    const response = http.post(AUTH, JSON.stringify({ email: `learner-${index}@perf.example.test`, password: "ci-only-fake-password-123", returnSecureToken: true }),
      params("emulator_signup", null, "setup", 200));
    requireCheck(response.status === 200, "actual emulator Auth signup succeeded");
    const signed = body(response);
    requireCheck(typeof signed.idToken === "string" && signed.idToken.length > 0 && typeof signed.localId === "string" && signed.localId.length > 0,
      "emulator issued token and identity");
    const onboard = post("/v1/auth/onboard", "onboard", signed.idToken, {}, 200, undefined, "setup");
    requireCheck(onboard.learner_id === signed.localId, "verified token resolves to actual user");
    users.push({ token: signed.idToken, subject: signed.localId });
  }
  requireCheck(users[0].subject !== users[1].subject, "distinct emulator identities");
  get("/v1/attempts/history", "unauthenticated_history", null, 401, "setup");
  get("/v1/attempts/history", "invalid_token_history", "synthetic-invalid-token", 401, "setup");
  return { users };
}

export default function(data) {
  const started = Date.now();
  const user = data.users[__VU - 1];
  const stranger = data.users[__VU % VUS];
  const answer = __VU === 1 ? "A" : "B";
  const correct = __VU === 1;
  const elapsed = 700 + __VU;
  const sessionId = uid(__VU, __ITER, "1");
  const attemptId = uid(__VU, __ITER, "2");
  const listed = get("/v1/questions?exam_id=rrb_ntpc&limit=1", "questions", user.token);
  requireCheck(noAnswerLeak(listed.questions), "question bank public projection (no key or grading fields)");
  const session = post("/v1/practice-sessions", "create_session", user.token,
    { exam_id: "rrb_ntpc", count: 1, mode: "practice" }, 201, sessionId);
  requireCheck(session.id === sessionId && session.question_ids.length === 1 && session.question_ids[0] === QUESTION, "durable session created");
  const path = `/v1/practice-sessions/${sessionId}`;
  const view = get(path, "read_session", user.token);
  requireCheck(view.id === sessionId && noAnswerLeak(view.questions) && view.answers.length === 0,
    "unanswered session has only public question fields");
  get(path, "other_user_session_denied", stranger.token, 404);
  const payload = { question_id: QUESTION, answer_given: answer, elapsed_ms: elapsed };
  const result = post(`${path}/answers`, "submit_answer", user.token, payload, 200, attemptId);
  requireCheck(result.saved === true && result.id === attemptId && result.is_correct === correct,
    "answer persisted with server-computed correctness");
  const replay = post(`${path}/answers`, "retry_answer", user.token, payload, 200, attemptId);
  requireCheck(replay.id === result.id && replay.saved && replay.is_correct === correct, "same idempotency key returns same attempt");
  const resumed = get(path, "resume_session", user.token);
  requireCheck(noAnswerLeak(resumed.questions) && Boolean(resumed.completed_at) && resumed.answers.length === 1 &&
    resumed.answers[0].id === attemptId && resumed.answers[0].answer_given === answer && resumed.answers[0].is_correct === correct,
    "completed session resumes exactly one submitted attempt");
  get(path, "other_user_completed_session_denied", stranger.token, 404);
  const history = get("/v1/attempts/history?limit=20", "history", user.token);
  requireCheck(history.attempts.length === __ITER + 1 && history.attempts.every(item => item.question_id === QUESTION &&
    item.answer_given === answer && item.is_correct === correct && item.elapsed_ms === elapsed && !Object.prototype.hasOwnProperty.call(item, "answer_key")),
    "own history only, no duplicated attempt or answer key");
  const summary = get("/v1/attempts/summary", "summary", user.token);
  requireCheck(summary.total_attempts === __ITER + 1 && summary.overall_accuracy_pct === (correct ? 100 : 0),
    "learner analytics are isolated and reflect durable submissions");
  completed.add(1);
  journeyDuration.add(Date.now() - started);
  sleep(0.15);
}

// k6's legacy summary export includes setup_data (synthetic bearer tokens).
// Publish only fixed numerical metrics; never setup data, groups or credentials.
export function handleSummary(data) {
  const names = [
    "http_reqs", "http_req_failed", "http_req_duration",
    "http_req_duration{phase:workload}", "checks",
    "learner_journeys_completed", "learner_journey_ms", "iterations", "vus", "vus_max",
  ];
  const metrics = {};
  for (const name of names) {
    const metric = data.metrics[name];
    if (metric) {
      metrics[name] = { values: metric.values, thresholds: metric.thresholds || {} };
    }
  }
  return { "/out/k6-authenticated-summary.json": JSON.stringify({
    scope: "local_firebase_emulators_only", production_acceptance: false, metrics,
  }, null, 2) + "\n" };
}
