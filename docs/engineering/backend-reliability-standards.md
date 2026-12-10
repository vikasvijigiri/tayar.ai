# Backend reliability standards

Status: mandatory engineering standard for every Tayar.ai backend service, API, worker, and external integration. Apply controls at the service boundary and use shared implementations rather than endpoint-specific ad hoc logic. A control is implemented only when its tests and operational evidence exist.

## Reliability rules

| Concern | Required default | Important exception |
|---|---|---|
| Connection pooling | Reuse lifecycle-managed async HTTP clients; set connection, keep-alive, pool-acquisition and connect/read/write timeouts. Close pools at shutdown. | Never share clients across incompatible event loops or leak tenant credentials between requests. |
| Caching | Cache only immutable/public or explicitly scoped derived data. Use canonical versioned keys, bounded TTL/size, invalidation, stampede protection and metrics. | Never shared-cache auth tokens, OTPs, user attempts, grades, profiles or personalized responses. Cache only validated successful results. |
| Idempotency | Every externally retriable write must have a durable idempotency key and payload hash, scoped by user/tenant + operation. Persist atomically with the business write. | Same key + same payload returns original result; same key + different payload returns 409. Redis may accelerate but cannot be the sole durable source for critical writes. |
| Throttling | Apply layered edge/IP, account/tenant, endpoint and expensive-operation quotas. Bound registries and return 429 + Retry-After. | Use a shared store for multi-instance consistency; process-local limits are only a single-instance safety net. |
| Backpressure | Bound in-flight requests, worker queues, pool wait, AI concurrency and per-user work. Fail fast with 503 + Retry-After when saturated. | Health/readiness and shutdown paths must remain responsive. |
| Retries | Retry only transient failures and only when the operation is safe to replay. Use exponential backoff, full/equal jitter, an overall deadline, a small attempt cap and Retry-After support. | Never blindly retry POST/PUT/PATCH/DELETE, token refresh, payment-like operations, attempt submission or billable AI generation. |
| Fallbacks | Define an explicit degraded response or secondary provider for each dependency. Validate fallback output and preserve source-of-truth semantics. | Never fall back to fabricated learning content, an unverified answer key, stale user state or a weaker authorization path. |
| Circuit breaking | Track consecutive dependency failures and temporarily stop sending work to a failing dependency; use half-open probes and bounded recovery. | Do not let circuit state hide a permanent configuration/authentication error. |
| Timeouts/cancellation | Set connect, pool, read and total operation budgets; propagate client cancellation and release semaphores/locks in finally. | Avoid retries that exceed the original request deadline. |
| Observability | Emit request IDs, latency, retry count, cache hit/miss, throttle/rejection count, pool saturation, fallback and circuit state. Keep labels low-cardinality. | Never log access tokens, OTPs, prompts, answer keys, personal data or raw idempotency keys. |

## Endpoint policy

- GET /v1/config: public short-lived cache; safe to retry on transient upstream errors if it ever becomes dependency-backed.
- Question/topic reads: authenticated reads are private, no-store at HTTP cache level unless a separately reviewed content-versioned cache is used behind authorization. Retry only transient GET failures.
- POST /v1/questions/{id}/answer: durable idempotency key + database uniqueness/transaction. Do not automatically replay the write; on ambiguous outcome, resolve by idempotency key and return the original result.
- POST /v1/auth/refresh: no generic retry. Refresh-token rotation can make replay unsafe; use explicit session/rotation semantics.
- POST /v1/ai/hint: exact cache only after authorization and verified-solution retrieval; coalesce concurrent identical requests; per-user quotas and bounded AI concurrency; fail over to another approved provider. Do not blindly retry billable provider POSTs.
- History/summary reads: safe GET retry policy, user-scoped authorization and no shared HTTP caching.

## Shared implementation contract

1. Each backend service must expose a single outbound-client lifecycle owner and a single retry policy module.
2. Each route must declare whether it is read-only, idempotent write, or non-idempotent operation.
3. Retry policy must be allowlisted by operation, not enabled globally for every HTTP request.
4. Cache policy must declare scope, key version, TTL, invalidation event, maximum size and fallback behavior.
5. Throttle policy must declare identity key, window/limit, distributed-store requirement and overload response.
6. Fallback policy must document what remains correct and what becomes unavailable when each dependency fails.
7. Every policy must have unit tests, API regression tests, integration tests where storage is involved, and staging fault/load evidence.

## Current implementation and known gaps

The current FastAPI backend already has a bounded process-local verified-hint cache and per-key single-flight locks, per-user hint throttling, AI concurrency semaphore and provider fallback, answer-submission idempotency, and (in the pooled-networking PR) lifecycle-managed HTTPX pools plus bounded API admission. These controls are not yet globally consistent across multiple instances.

The pooled-networking increment adds a bounded retry helper for safe upstream GET requests only. It deliberately does not retry answer writes, refresh-token rotation, or billable AI POSTs. Distributed Redis/KV cache, distributed idempotency coordination, global quotas, circuit breakers and production fault-injection/load evidence remain separate rollout items.

## Definition of done

A backend endpoint is not production-ready until its retry/cache/throttle/idempotency/fallback behavior is explicitly classified, failure-path tests pass, metrics are observable, and multi-instance behavior is tested wherever the control is expected to be global.