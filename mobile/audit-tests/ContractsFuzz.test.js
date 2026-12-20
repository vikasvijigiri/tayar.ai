import fc from "fast-check";
import * as contracts from "../src/domain/contracts";

const validators = [
  contracts.isCourseCatalog, contracts.isQuestion, contracts.isQuestionPage,
  contracts.isTopicPerformance, contracts.isAttemptSummary, contracts.isAttemptHistory,
  contracts.isTodayHome, contracts.isAnswerFeedback, contracts.isFirestoreReadiness,
];

const basePage = {
  exam_id: "rrb_ntpc", questions: [], total_count: 0,
  strategy: "baseline", focus_topic: null,
};

test("all public API validators are total boolean functions over JSON inputs", () => {
  fc.assert(fc.property(fc.jsonValue(), payload => {
    for (const validate of validators) expect(typeof validate(payload)).toBe("boolean");
  }), { seed: 27605, numRuns: 1000 });
});

test("question strategy must be an exact wire string, without coercion", () => {
  fc.assert(fc.property(fc.jsonValue(), strategy => {
    const valid = typeof strategy === "string" &&
      ["baseline", "mixed_baseline", "weak_topic_focus"].includes(strategy);
    expect(contracts.isQuestionPage({ ...basePage, strategy })).toBe(valid);
  }), { seed: 27606, numRuns: 1000 });
  expect(contracts.isQuestionPage({ ...basePage, strategy: ["baseline"] })).toBe(false);
  expect(contracts.isQuestionPage({ ...basePage, strategy: { toString: null } })).toBe(false);
});

test("published question payloads never expose an answer key", () => {
  const text = fc.string({ minLength: 1 }).filter(s => s.trim().length > 0);
  fc.assert(fc.property(text, text, fc.array(text, { minLength: 4, maxLength: 4 }),
    fc.nat(), fc.jsonValue(), (id, question_text, options, source_page, answer_key) => {
      const question = { id, exam_id: "rrb_ntpc", question_text, options,
        source_document: "Source", source_page };
      expect(contracts.isQuestion(question)).toBe(true);
      expect(contracts.isQuestion({ ...question, answer_key })).toBe(false);
    }), { seed: 27607, numRuns: 500 });
});

test("a valid option fallback cannot hide malformed alternative text fields", () => {
  const nonString = fc.jsonValue().filter(value => typeof value !== "string");
  fc.assert(fc.property(fc.constantFrom("text", "value", "label", "key"), nonString,
    (field, invalid) => {
      const fallback = field === "label" ? "text" : "label";
      const question = { id: "id", exam_id: "rrb_ntpc", question_text: "Question?",
        options: [{ [fallback]: "Valid", [field]: invalid }, "B", "C", "D"],
        source_document: "Source", source_page: 1 };
      expect(contracts.isQuestion(question)).toBe(false);
    }), { seed: 27608, numRuns: 1000 });
});
