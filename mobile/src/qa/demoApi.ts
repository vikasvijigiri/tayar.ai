import type { AttemptHistoryItem, AttemptSummary, Question } from "../domain/contracts";

const SOURCE = "Tayar.ai QA fixture set";
const questions: Question[] = [
  { id: "qa-q-01", exam_id: "rrb_ntpc", topic: "Ratio and Proportion", question_text: "Four pens cost ₹28. What is the cost of ten pens at the same rate?", options: ["A) ₹60", "B) ₹65", "C) ₹70", "D) ₹75"], source_document: SOURCE, source_page: "QA-01", difficulty: "easy" },
  { id: "qa-q-02", exam_id: "rrb_ntpc", topic: "Percentage", question_text: "What is 25% of 360?", options: ["A) 80", "B) 90", "C) 100", "D) 110"], source_document: SOURCE, source_page: "QA-02", difficulty: "easy" },
  { id: "qa-q-03", exam_id: "rrb_ntpc", topic: "Number System", question_text: "Find the HCF of 42 and 56.", options: ["A) 7", "B) 14", "C) 21", "D) 28"], source_document: SOURCE, source_page: "QA-03", difficulty: "easy" },
  { id: "qa-q-04", exam_id: "rrb_ntpc", topic: "Time and Work", question_text: "A can complete a job in 10 days and B in 15 days. How many days will they take together?", options: ["A) 5", "B) 6", "C) 7", "D) 8"], source_document: SOURCE, source_page: "QA-04", difficulty: "medium" },
  { id: "qa-q-05", exam_id: "rrb_ntpc", topic: "Speed, Time and Distance", question_text: "A 150 m train moves at 54 km/h. How long does it take to pass a pole?", options: ["A) 8 seconds", "B) 9 seconds", "C) 10 seconds", "D) 12 seconds"], source_document: SOURCE, source_page: "QA-05", difficulty: "medium" },
  { id: "qa-q-06", exam_id: "rrb_ntpc", topic: "Average", question_text: "What is the average of 8, 12, 16 and 20?", options: ["A) 12", "B) 14", "C) 15", "D) 16"], source_document: SOURCE, source_page: "QA-06", difficulty: "easy" },
  { id: "qa-q-07", exam_id: "rrb_ntpc", topic: "Simple Interest", question_text: "Find the simple interest on ₹2,000 at 5% per annum for 3 years.", options: ["A) ₹250", "B) ₹280", "C) ₹300", "D) ₹350"], source_document: SOURCE, source_page: "QA-07", difficulty: "easy" },
  { id: "qa-q-08", exam_id: "rrb_ntpc", topic: "Ratio and Proportion", question_text: "Two numbers are in the ratio 2:3 and their sum is 75. What is the smaller number?", options: ["A) 25", "B) 30", "C) 35", "D) 45"], source_document: SOURCE, source_page: "QA-08", difficulty: "easy" },
  { id: "qa-q-09", exam_id: "rrb_ntpc", topic: "LCM and HCF", question_text: "Find the LCM of 15 and 20.", options: ["A) 30", "B) 45", "C) 60", "D) 75"], source_document: SOURCE, source_page: "QA-09", difficulty: "easy" },
  { id: "qa-q-10", exam_id: "rrb_ntpc", topic: "Pipe and Cistern", question_text: "One pipe fills a tank in 6 hours and another in 3 hours. How long do they take together?", options: ["A) 1 hour", "B) 2 hours", "C) 3 hours", "D) 4 hours"], source_document: SOURCE, source_page: "QA-10", difficulty: "medium" },
];
const answerKeys: Record<string, string> = {
  "qa-q-01": "C", "qa-q-02": "B", "qa-q-03": "B", "qa-q-04": "B", "qa-q-05": "C",
  "qa-q-06": "B", "qa-q-07": "C", "qa-q-08": "B", "qa-q-09": "C", "qa-q-10": "B",
};
const solutions: Record<string, string[]> = {
  "qa-q-01": ["Unit cost = ₹28 ÷ 4 = ₹7", "Cost of 10 pens = 10 × ₹7 = ₹70"],
  "qa-q-02": ["25% = 1/4", "360 ÷ 4 = 90"],
  "qa-q-03": ["42 = 2 × 3 × 7", "56 = 2³ × 7", "Common prime factors give HCF = 2 × 7 = 14"],
  "qa-q-04": ["Combined work per day = 1/10 + 1/15 = 1/6", "They complete the job in 6 days"],
  "qa-q-05": ["54 km/h = 54 × 5/18 = 15 m/s", "Time = 150 ÷ 15 = 10 seconds"],
  "qa-q-06": ["Sum = 8 + 12 + 16 + 20 = 56", "Average = 56 ÷ 4 = 14"],
  "qa-q-07": ["SI = P × R × T ÷ 100", "SI = 2000 × 5 × 3 ÷ 100 = ₹300"],
  "qa-q-08": ["Total parts = 2 + 3 = 5", "One part = 75 ÷ 5 = 15", "Smaller number = 2 × 15 = 30"],
  "qa-q-09": ["15 = 3 × 5 and 20 = 2² × 5", "LCM = 2² × 3 × 5 = 60"],
  "qa-q-10": ["Combined rate = 1/6 + 1/3 = 1/2 tank per hour", "Time = 1 ÷ 1/2 = 2 hours"],
};

let attemptCount = 12;
let correctCount = 9;
const history: AttemptHistoryItem[] = [
  { question_id: "qa-q-02", question_text: questions[1].question_text, topic: "Percentage", is_correct: true, answer_given: "B", elapsed_ms: 18000, created_at: "2026-11-29T10:15:00.000Z", source_document: SOURCE, source_page: "QA-02" },
  { question_id: "qa-q-04", question_text: questions[3].question_text, topic: "Time and Work", is_correct: false, answer_given: "C", elapsed_ms: 31000, created_at: "2026-11-29T10:12:00.000Z", source_document: SOURCE, source_page: "QA-04" },
  { question_id: "qa-q-03", question_text: questions[2].question_text, topic: "Number System", is_correct: true, answer_given: "B", elapsed_ms: 21000, created_at: "2026-11-29T10:08:00.000Z", source_document: SOURCE, source_page: "QA-03" },
];
const idempotentAnswers = new Map<string, unknown>();

function jsonResponse(data: unknown, status = 200): Response {
  const body = JSON.stringify(data);
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
    text: async () => body,
  } as Response;
}

function textResponse(body: string): Response {
  return {
    ok: true,
    status: 200,
    json: async () => ({}),
    text: async () => body,
  } as Response;
}

function buildSummary(): AttemptSummary {
  const topicPerformance = [
    { topic: "Time and Work", attempts: 4, correct: 2, accuracy_pct: 50, average_time_ms: 31000, confidence_pct: 62, repeat_accuracy_pct: 50, revision_priority: 1 },
    { topic: "Percentage", attempts: 4, correct: 3, accuracy_pct: 75, average_time_ms: 22000, confidence_pct: 78, repeat_accuracy_pct: 75, revision_priority: 2 },
    { topic: "Number System", attempts: 4, correct: 4, accuracy_pct: 100, average_time_ms: 19000, confidence_pct: 90, repeat_accuracy_pct: 100, revision_priority: 3 },
  ];
  return {
    exam_id: "rrb_ntpc",
    total_attempts: attemptCount,
    overall_accuracy_pct: attemptCount > 0 ? Math.round((correctCount / attemptCount) * 100) : null,
    last_5_accuracy_pct: 80,
    average_time_seconds: 24,
    repeat_accuracy_pct: 75,
    topic_performance: topicPerformance,
    weakest_topic: topicPerformance[0],
  };
}

function getPathAndParams(rawUrl: string): { path: string; params: URLSearchParams } {
  const withoutOrigin = rawUrl.replace(/^https?:\/\/[^/]+/i, "");
  const [path, query = ""] = withoutOrigin.split("?");
  return { path, params: new URLSearchParams(query) };
}

function getHeader(headers: RequestInit["headers"], name: string): string | undefined {
  if (!headers) return undefined;
  if (Array.isArray(headers)) {
    const found = headers.find(([key]) => key.toLowerCase() === name.toLowerCase());
    return found?.[1];
  }
  const record = headers as Record<string, string>;
  const key = Object.keys(record).find(item => item.toLowerCase() === name.toLowerCase());
  return key ? record[key] : undefined;
}

export function getQaDemoResponse(rawUrl: string, init: RequestInit = {}): Response {
  const { path, params } = getPathAndParams(rawUrl);
  const method = (init.method || "GET").toUpperCase();

  if (path === "/health") {
    return jsonResponse({ status: "ok", service: "tayar-ai-api", version: "qa-demo" });
  }
  if (path === "/health/ready") {
    return jsonResponse({ status: "ready", dependencies: { supabase: "connected", question_bank: "available", ai_provider_configured: true } });
  }
  if (path === "/v1/config") {
    return jsonResponse({
      supabase_url: "https://qa-demo.invalid",
      supabase_anon_key: "qa-demo-anon-key",
      supported_exams: [{ id: "rrb_ntpc", name: "RRB NTPC" }],
      adaptive_metrics: ["accuracy", "speed", "topic_performance"],
    });
  }
  if (path === "/metrics") {
    return textResponse("# HELP tayar_http_requests_total Total API requests\ntayar_http_requests_total{method=\"GET\",path=\"/health\"} 1\n# HELP tayar_http_request_duration_seconds API request duration\ntayar_http_request_duration_seconds_count 1\n");
  }
  if (path === "/v1/questions" && method === "GET") {
    const limit = Math.max(1, Math.min(20, Number(params.get("limit") || 10)));
    const offset = Math.max(0, Number(params.get("offset") || 0));
    return jsonResponse({ exam_id: "rrb_ntpc", questions: questions.slice(offset, offset + limit), total_count: questions.length, strategy: "baseline", focus_topic: null });
  }
  if (path === "/v1/attempts/summary" && method === "GET") {
    return jsonResponse(buildSummary());
  }
  if (path === "/v1/attempts/history" && method === "GET") {
    const limit = Math.max(1, Math.min(100, Number(params.get("limit") || 20)));
    const offset = Math.max(0, Number(params.get("offset") || 0));
    return jsonResponse({ exam_id: "rrb_ntpc", limit, offset, attempts: history.slice(offset, offset + limit) });
  }
  if (path === "/v1/ai/hint" && method === "POST") {
    return jsonResponse({ hint: "Start by identifying the unit rate, then scale it to the quantity asked. Keep the calculation to one clean step.", provider: "QA demo fixture" });
  }
  const answerMatch = path.match(/^\/v1\/questions\/([^/]+)\/answer$/);
  if (answerMatch && method === "POST") {
    const questionId = answerMatch[1];
    const idempotencyKey = getHeader(init.headers, "Idempotency-Key") || questionId;
    const previous = idempotentAnswers.get(idempotencyKey);
    if (previous) return jsonResponse(previous);
    let payload: { answer_given?: string; elapsed_ms?: number } = {};
    try { payload = JSON.parse(String(init.body || "{}")); } catch { return jsonResponse({ detail: "Invalid QA demo request body" }, 400); }
    const question = questions.find(item => item.id === questionId);
    const answerKey = answerKeys[questionId];
    if (!question || !answerKey) return jsonResponse({ detail: "Unknown QA demo question" }, 404);
    const isCorrect = payload.answer_given === answerKey;
    attemptCount += 1;
    if (isCorrect) correctCount += 1;
    history.unshift({
      question_id: question.id,
      question_text: question.question_text,
      topic: question.topic,
      is_correct: isCorrect,
      answer_given: String(payload.answer_given || ""),
      elapsed_ms: Math.max(0, Number(payload.elapsed_ms || 0)),
      created_at: new Date().toISOString(),
      source_document: SOURCE,
      source_page: question.source_page,
    });
    const feedback = {
      saved: true,
      is_correct: isCorrect,
      answer_key: answerKey,
      solution_steps: solutions[questionId] || ["Review the worked method and check the arithmetic."],
      source_document: SOURCE,
      source_page: question.source_page,
    };
    idempotentAnswers.set(idempotencyKey, feedback);
    return jsonResponse(feedback);
  }

  return jsonResponse({ detail: "Route not available in QA demo mode" }, 404);
}
