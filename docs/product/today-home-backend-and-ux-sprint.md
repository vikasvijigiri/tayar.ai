# Today/Home backend and UX sprint

**Implementation status:** `12c080f` adds the authenticated `/v1/today` read
model, mobile contract validation, loading/error states, goal/recommendation
cards, and the Today interaction hierarchy. `2f19cb6` refines recommendation
actions. Deployment and hosted acceptance remain pending.

**Objective:** make the Today screen the fastest, clearest route from app open to
the next useful study action.

**Sprint outcome:** one authenticated, cacheable Today contract drives a focused
home experience with a primary action, daily goal, personalized recommendation,
revision due state, and honest loading/empty/error states.

## Current-state audit

The current mobile Today screen already provides:

- Greeting and RRB NTPC exam context.
- A primary “Start” practice action.
- Accuracy, last-five, and question-count metrics.
- Continue/review/revise/browse shortcuts.
- Summary and history requests loaded separately after sign-in.
- A verified question-bank request loaded separately after sign-in.

The main gaps are:

| Gap | Current consequence | Priority |
|---|---|---|
| No `/v1/today` aggregate contract | Home waits on multiple requests and composes incomplete state locally | P0 |
| No daily goal/streak model | No clear “what should I do today?” motivation | P1 |
| No durable continue/resume recommendation | “Continue practice” starts a fresh set instead of resuming meaningful work | P0 |
| Revision due exists separately but is not a Today decision | Weak-topic action is generic when history is sparse | P1 |
| No content freshness/version metadata | Daily content and source updates cannot be explained clearly | P1 |
| No home analytics events | CTA placement and drop-off cannot be measured | P1 |
| Learner services are currently feature-flagged off | Saved sessions and resume experience are unavailable in live config | P0 |
| Free Render latency is high | Multiple home calls amplify cold-start and network delay | P0 |

## Proposed backend contract

Add an authenticated, read-only aggregate endpoint:

```http
GET /v1/today?exam_id=rrb_ntpc
Authorization: Bearer <Firebase token>
```

Response shape:

```json
{
  "schema_version": "today.v1",
  "exam": {"id": "rrb_ntpc", "name": "RRB NTPC"},
  "goal": {
    "target_questions": 10,
    "completed_questions": 3,
    "progress_pct": 30,
    "streak_days": 2,
    "timezone": "Asia/Kolkata"
  },
  "primary_action": {
    "type": "continue_practice",
    "label": "Continue practice",
    "reason": "Complete today’s 10-question set",
    "session_id": null
  },
  "recommendation": {
    "type": "weak_topic",
    "topic_id": "percentage",
    "title": "Strengthen percentages",
    "detail": "62% accuracy across 8 attempts",
    "action": "start_revision"
  },
  "revision": {"due_count": 0, "oldest_due_at": null},
  "metrics": {
    "overall_accuracy_pct": null,
    "last_5_accuracy_pct": null,
    "total_attempts": 0
  },
  "content": {
    "verified_question_count": 50,
    "bank_version": "rrb_ntpc.v1",
    "updated_at": "2026-12-16T00:00:00Z"
  },
  "generated_at": "2026-12-16T00:00:00Z"
}
```

Contract rules:

- Firebase identity determines the learner; never accept a client user ID.
- Return only the learner’s own metrics and session identifiers.
- Do not include answer keys, solution steps, raw provider data, or private
  moderation fields.
- Use `Cache-Control: private, no-store` for personalized responses.
- Support an `ETag` only if it is derived from the authenticated learner’s
  versioned response and cannot reveal another learner’s state.
- Return a stable empty state for a new learner instead of a 404.
- Keep the endpoint read-only and idempotent.
- Use a bounded timeout and partial-result fallback when revision or analytics
  data is temporarily unavailable.

## Backend data model

Use Firestore as the durable source of truth:

```text
users/{uid}/learning_preferences/current
users/{uid}/daily_progress/{yyyy-mm-dd}
users/{uid}/practice_sessions/{sessionId}
users/{uid}/revision_items/{questionId}
users/{uid}/analytics/current
question_banks/{bankVersion}/questions/{questionId}
```

Do not create a separate duplicated “home database.” The Today response should
be a read model assembled from these records. If measurements show that the
read path is too slow, add a transactionally refreshed per-user projection;
never make the client issue six independent calls to reconstruct the home page.

## Today screen information architecture

Recommended order:

1. **Header:** greeting, exam switcher, profile/settings.
2. **Daily goal card:** progress ring/bar, “3 of 10 questions,” and one clear CTA.
3. **Continue card:** resume an unfinished session; otherwise start a short set.
4. **Personal recommendation:** weakest topic or revision due, with an explicit
   reason and one action.
5. **Compact metrics:** accuracy, recent accuracy, and attempts; secondary to the
   action cards.
6. **Quick actions:** Practice, Revision, Progress, Learn—no more than four.
7. **Bottom navigation:** four top-level destinations only.

The screen should not become a feed of competing banners. Use progressive
disclosure: surface one next action first, then reveal supporting detail on
request. This follows the principle that what appears initially should signal
what matters most ([Nielsen Norman Group](https://www.nngroup.com/articles/progressive-disclosure/)).

## UI/UX rules for productivity, readability, and clickability

- One primary CTA per viewport; secondary actions use lower visual weight.
- Use short action labels: “Continue,” “Start 10 questions,” “Revise topic.”
- Put the reason beside the action, not in a separate information block.
- Keep body text at readable sizes and support system font scaling.
- Maintain at least 48dp touch targets and visible focus/pressed states.
- Keep four bottom destinations; Material guidance recommends three to five and
  warns against overcrowding ([Material bottom navigation](https://m1.material.io/components/bottom-navigation.html)).
- Use stable card anatomy: eyebrow → title → supporting detail → action.
- Prefer one calm accent color for the primary action; reserve red for errors.
- Use skeletons that match the final layout; never shift the CTA after loading.
- Provide explicit empty states for new learners and explicit retry states for
  network failures.
- Use accessible labels, not icon-only controls, and test with large font scale.
- Avoid autoplay, urgency manipulation, ad-like banners, and excessive streak
  pressure. Motivation should support study outcomes, not replace them.

Learning-app evidence supports a visible daily goal, immediate progress, and a
clear next lesson: Duolingo describes separating streak completion from the
daily goal so the two signals remain understandable ([Duolingo streak redesign](https://blog.duolingo.com/improving-the-streak/)); Khan Academy describes a learner home with recommendations and progress surfaced on the dashboard ([Khan Academy learner home](https://support.khanacademy.org/hc/en-us/articles/360030629852-What-is-my-Learner-Home-page-and-what-can-I-do-there)).

Exam-prep competitors commonly expose daily quizzes, subject-wise quizzes,
current affairs, previous papers, videos, and job alerts ([Adda247 app features](https://www.adda247.com/adda247-app.html)). For Tayar, these should be introduced only when each has verified content, ownership rules, freshness metadata, and a clear reason to appear on Today.

## Sprint backlog

### P0 — Backend foundation

- Define and approve the `today.v1` schema.
- Implement the authenticated aggregate endpoint.
- Add two-user isolation, empty-state, stale-token, and partial-failure tests.
- Connect resume-session state without exposing another learner’s session.
- Return verified bank count/version and recommendation provenance.
- Add response timing and cache-hit instrumentation.
- Add one mobile client request with skeleton/loading/error states.

### P1 — Learning productivity

- Add daily goal preferences with Asia/Kolkata timezone handling.
- Add streak calculation with missed-day behavior documented and tested.
- Add due-revision count and deterministic weak-topic recommendation.
- Add “continue where you stopped” session resume.
- Add event telemetry for `today_viewed`, `primary_cta_clicked`,
  `recommendation_clicked`, `goal_completed`, and `today_retry`.
- Add content freshness/version display and editorial invalidation.

### P2 — Content and engagement

- Add daily verified quiz only after source and answer review.
- Add current-affairs module with explicit publication date and expiry policy.
- Add previous-paper entry points with provenance and licensing review.
- Add notifications/reminders only after consent, timezone, and opt-out support.
- Add experiments only after baseline metrics and a privacy review.

## Role assignment

| Role | Sprint responsibility |
|---|---|
| Backend engineer | `today.v1`, read model, authorization, fallbacks, performance |
| Firebase/data engineer | Firestore indexes, per-user projections, timezone/streak correctness |
| Frontend/mobile engineer | Single Today request, skeletons, retry, state transitions |
| UI/UX engineer | Information hierarchy, card anatomy, visual hierarchy, copy |
| QA engineer | Acceptance matrix across new/existing learners and degraded network |
| Test-automation engineer | API contract, two-user isolation, Maestro Today flows |
| Observability engineer | Latency, errors, cache hits, CTA and recommendation events |
| Security/privacy engineer | BOLA, no-store, consent, telemetry minimization |
| Content engineer | Question provenance, bank version, freshness and review status |
| Product/release owner | Prioritization, experiment guardrails, go/no-go |

## Acceptance criteria

- A signed-in learner receives the full Today state with one API request.
- A new learner sees a useful baseline CTA without fabricated progress.
- A returning learner sees the correct resume/revision recommendation.
- Two learners cannot observe each other’s sessions, metrics, or events.
- No answer key or solution step appears in the Today payload.
- Home warm-response p95 target is ≤500 ms; cold/free-tier performance is
  measured separately and reported honestly.
- The primary CTA is reachable without scrolling on supported compact devices.
- Typecheck, API contract tests, accessibility checks, and focused Maestro flow
  pass before release.

