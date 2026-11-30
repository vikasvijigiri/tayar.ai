# AI caching and duplicate-inference design

Status: design target; only the existing process-local verified-hint cache is currently implemented. Do not describe Redis-backed or semantic caching as live until the infrastructure and tests are deployed.

## Goals

- Avoid paying for repeated identical or safely equivalent AI work.
- Coalesce concurrent misses so one upstream inference serves all equivalent waiters.
- Keep cache behavior correct across content, prompt, model, and policy changes.
- Never leak user-specific data across accounts or bypass authorization.
- Bound memory, Redis connections, wait time, and upstream AI concurrency.

## Cache layers

1. **L0 request-local memoization** for repeated work within one request.
2. **L1 process-local bounded LRU** for hot immutable data; an optimization only, never the source of truth.
3. **L2 shared Redis/managed Key Value** for cross-worker exact-result cache, idempotency records, distributed single-flight leases, rate limits, and short-lived coordination.
4. **Optional semantic candidate index** (pgvector or a dedicated vector index) to retrieve candidate prior answers. Semantic similarity is not sufficient by itself to return an answer.

## Exact AI cache key

Build a canonical, versioned key from a stable JSON payload containing:
- operation/task type and schema version
- normalized question and all answer-affecting context
- exam, topic, locale, difficulty, and relevant learner context
- verified source/solution content digest
- system and user prompt-template versions
- provider/model identifier and model revision where available
- temperature, token/output constraints, and safety-policy version
- tenant/user scope whenever any input or output is personalized

Hash the canonical payload with SHA-256. Do not put raw prompts, access tokens, email addresses, phone numbers, or other secrets in Redis keys or logs.

## Semantic reuse policy

Semantic lookup is opt-in per endpoint. It may return a cached answer only after:
- authorization and access checks have already succeeded;
- candidate belongs to the same exam/content version and compatible scope;
- a calibrated similarity threshold and intent/constraint checks pass;
- source digest, prompt version, answer schema, locale, and model/policy compatibility pass;
- deterministic post-validation confirms the answer is valid for the current request.

Never semantic-cache user-specific coaching, attempt history, grades, adaptive recommendations, account data, or mutations. Never reuse a cached answer for a changed numerical value, date, named entity, negation, requested format, or other answer-changing constraint. When uncertain, call the model.

## Single-flight / duplicate suppression

On cache miss, acquire a short Redis lease using SET key token NX PX. The lease holder computes once and publishes the validated result. Other callers wait with bounded jitter and poll the shared cache; they must not immediately start another model call. Use token-checked Lua compare-and-delete on release, lease renewal for long calls, bounded wait time, and a fencing/version token to prevent a late worker overwriting a newer result. If Redis is unavailable, fail open to the existing bounded per-process lock plus AI concurrency limit; never allow unbounded inference fan-out.

## Idempotency

For write operations, require a client-generated idempotency key and store (user_id, route, key) with a request-payload hash and final response. Same key + same payload returns the original result; same key + different payload returns 409. Persist the record transactionally with the write in Postgres/Supabase. Redis may accelerate lookup but must not be the sole durable record for submissions/attempts.

Idempotency is not a substitute for AI response caching: it deduplicates a logical write, while exact/semantic caches deduplicate inference.

## TTL and invalidation

- Static public configuration: short CDN/browser TTL with explicit versioning.
- Published question/topic metadata: cache by content revision; purge or advance revision on publish/edit/retire.
- Verified hint/solution generation: cache by verified-solution digest, hint level, prompt version, model/policy version; initial TTL 1 hour, adjustable from measured freshness and cost.
- Generic educational explanations: only where answer is not user-specific and source/version context is stable; conservative TTL and mandatory provenance.
- Auth, tokens, attempts, learner profiles, grades, and personalized responses: no shared HTTP caching; private scoped cache only when explicitly justified.
- Errors, timeouts, partial generations, and unvalidated model output: never cache.

## Operations and observability

Record cache hit/miss, semantic candidate acceptance/rejection, coalesced waiter count, lock contention/timeouts, stale serves, evictions, Redis latency/errors, tokens saved, AI calls avoided, and end-to-end latency. Avoid high-cardinality labels and never log user prompts or secrets. Add dashboards and alerts for hit ratio, stampedes, cache corruption, Redis saturation, and AI spend.

## Rollout gates

1. Keep current local hint cache as a safe fallback.
2. Provision a dedicated production Redis/managed KV (not an unrelated or suspended service), with TLS, auth, private networking, memory/eviction policy, backups/HA appropriate to the service tier, and explicit budget approval.
3. Add typed cache interface and Redis implementation; test multi-worker behavior, lease expiry, crash recovery, payload mismatch, invalidation, privacy boundaries, and Redis outage.
4. Add exact cross-worker hint cache and single-flight first.
5. Add semantic candidate retrieval only for explicitly approved non-personalized endpoints after offline evaluation for false matches.
6. Run staged load, burst, and soak tests before production rollout.

## Current implementation boundary

The current PR contains a process-local bounded hint cache and per-key lock. It does not yet provide Redis, cross-instance deduplication, semantic similarity search, or globally consistent idempotency. Those require a shared infrastructure dependency and staged verification; do not claim those capabilities until implemented and tested.
