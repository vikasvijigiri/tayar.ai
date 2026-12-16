# Verified question and test-content caching

Status: implementation design for Sprint 1/Sprint 2 transition. Firestore is
the durable source of truth; process-local caching is an optimization only.

## Objectives

- Never regenerate an unchanged verified MCQ or explanation.
- Keep answer keys and grading metadata outside client-readable documents.
- Make published content immutable and reproducible for historical attempts.
- Bound memory, Firestore reads, AI calls, and cache-stampede behaviour.
- Preserve learner isolation: attempts, grades, and recommendations are never
  shared through a global cache.

## Durable Firestore model

Use versioned, immutable content identities:

```text
exam_versions/{examId}:{version}
question_banks/{bankId}/questions/{questionId}
question_banks/{bankId}/answer_keys/{questionId}
question_banks/{bankId}/explanations/{contentHash}:{promptVersion}:{model}
test_blueprints/{examId}:{version}:{blueprintId}
```

Every question stores `content_hash`, `source_revision`, `status` (`draft`,
`review`, `published`, `retired`), and timestamps. A normalized question,
options, source answer, locale, and schema version produce the hash. Editing a
published question creates a new bank/version; it does not mutate content used
by an existing attempt.

`questions` contains only learner-safe fields. `answer_keys` is server-only and
is read through the backend Admin SDK. Firestore rules must deny clients both
answer-key reads and writes. The backend must validate that the requested
question belongs to the requested published bank before returning it.

Test blueprints contain question IDs and deterministic selection/order rules.
Learner attempts contain the selected IDs and user-scoped answers separately;
an attempt is never a cache entry.

## Retrieval and cache policy

Use cache-aside retrieval:

```text
request → bounded process cache → Firestore → validated generation (if allowed)
                                      ↓
                              durable generated artifact
```

The process cache uses bounded size and TTL. It may be discarded at any time;
correctness must not depend on it. A shared cache such as Redis/managed KV is
optional and requires measured traffic, security review, and budget approval.
Do not add it merely to compensate for missing indexes or inefficient queries.

Cache keys include operation, bank/version, `content_hash`, prompt/schema
version, model revision, locale, and safety-policy version. Never include raw
phone numbers, email addresses, bearer tokens, prompts, or learner answers in
keys or logs.

Only validated, non-personalized artifacts may be shared. Never cache answer
submissions, history, progress, grades, learner profiles, recovery/deletion
responses, or user-specific coaching globally.

## Duplicate-generation control

Generated explanations use a durable status (`pending`, `ready`, `failed`, or
`review_required`) and a short lease. The first worker owns a miss; concurrent
requests wait for the same content hash or receive a bounded retry response.
Lease expiry must allow recovery after a crashed worker. Errors, partial output,
and unvalidated model responses are never cached as successful artifacts.

Pre-generate explanations for approved question batches where practical. The
learner request path should retrieve reviewed artifacts, not invoke AI by
default. Any fallback generation must enforce an AI concurrency limit and
idempotent content key.

## HTTP and invalidation rules

- Public exam metadata and published question pages may use `ETag` and short
  `Cache-Control` TTLs.
- Authenticated responses, answer submissions, answer keys, and learner state
  must be private and non-cacheable.
- Versioned content is invalidated by publishing a new bank/version, not by
  deleting data needed by historical attempts.
- Retire a question by status; preserve its content hash and provenance for
  audit and reproducible grading.

## Metrics and alerts

Expose low-cardinality metrics by route, cache tier, content type, and result:

- `content_cache_hits_total` / `content_cache_misses_total`
- `content_cache_evictions_total`
- `content_cache_stale_reads_total`
- `content_generation_requests_total`
- `content_generation_coalesced_total`
- `content_generation_failures_total`
- `content_generation_seconds` (p50/p95/p99)
- `content_firestore_reads_total`
- `content_ai_calls_avoided_total`

Do not label metrics with question IDs, user IDs, prompts, phone numbers, or
tokens. Alert on sudden miss-rate increases, duplicate-generation spikes,
validation failures, Firestore error-rate increases, and AI calls exceeding the
approved budget. Track hit ratio and latency separately for public content and
generated explanations.

## Rollout and acceptance

1. Backfill hashes and versions for existing verified questions in a disposable
   environment; reject collisions rather than silently merging records.
2. Enable read-through caching for published question reads only, with a kill
   switch and metrics.
3. Add generated-artifact caching after schema/source validation tests pass.
4. Verify two-user answer-key denial, version isolation, cache stampede
   suppression, stale-version behaviour, malformed artifact rejection, and
   cache outage fallback.
5. Compare Firestore reads, AI calls, p95 latency, and error rates before and
   after rollout. Keep the feature disabled if correctness or authorization
   metrics regress.

The free-tier baseline should use Firestore plus bounded process memory. A
shared cache is a later optimization, not a prerequisite for correctness.
