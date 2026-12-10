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

The current FastAPI backend has lifecycle-managed HTTPX pools, bounded API admission, answer-submission idempotency backed by the database, and authenticated metrics. The optional Redis adapter adds cross-replica verified-hint caching, owner-token single-flight locks, atomic per-user sliding-window quotas, a shared AI-provider circuit breaker with one half-open probe, and a global AI-provider concurrency cap. These distributed controls activate only when REDIS_URL is configured and Redis passes the application startup ping. Without REDIS_URL, the bounded process-local cache, locks, throttles, semaphore and circuit breakers remain active. The production Render service does not yet configure Redis and must remain single-instance until staging rollout gates pass.

The pooled-networking increment adds a bounded retry helper for safe upstream GET requests only. It deliberately does not retry answer writes, refresh-token rotation, or billable AI POSTs. Durable answer idempotency remains database-backed and does not depend on Redis. Redis integration tests run against an ephemeral Redis 7 service in backend CI; production fault-injection, two-process staging verification and capacity testing remain outstanding.


## Current FastAPI route policy matrix

This matrix is the endpoint-level implementation checklist for the routes currently registered in `backend/app/main.py`. Reconcile it whenever a route is added, renamed, or removed.

| Route | Operation class | Required controls | Retry/cache rule |
|---|---|---|---|
| `GET /health` | Local liveness read | Constant-time response; no dependency calls; excluded from normal admission queue; bounded response | No retry or cache needed |
| `GET /health/ready` | Dependency readiness read | Short dependency timeout; minimal Supabase checks; no secret values in output; excluded from normal admission queue | Safe upstream GET retry within the readiness deadline; no response cache |
| `GET /metrics` | Operational telemetry read | Bearer token required; endpoint disabled when token is not configured; low-cardinality metrics; excluded from normal admission queue | No retry/cache; never expose publicly by default |
| `GET /v1/config` | Public configuration read | Strictly public fields only; request tracing; bounded payload | Short public cache is acceptable; safe retry only if dependency-backed later |
| `POST /v1/attempts/preview` | Non-persistent developer-only write-shaped request | Disabled by default; strict schema and body limits; do not expose as a production learner workflow | No automatic retry; no cache |
| `GET /v1/questions` | Public verified-content read; optional authenticated adaptive read | Validate exam/pagination; return only active source-verified public fields; when a token is supplied, verify it and scope adaptive history to that user | Safe upstream GET retry; public content may be cached only by content revision; authenticated adaptive responses must be private/no-store |
| `POST /v1/ai/hint` | Authenticated, billable AI operation | Verify user; retrieve verified solution server-side; per-user quota; bounded AI concurrency; bounded single-flight; per-provider circuit breaker; provider fallback with output validation. When REDIS_URL is configured, cache, quota, single-flight, provider breaker and the global AI concurrency cap are shared across replicas | Cache only validated exact hints using all answer-affecting inputs; do not blindly retry provider POSTs |
| `POST /v1/auth/refresh` | Token-rotation mutation | Validate refresh-token size; strict IP/account throttling; never log token; protect provider credentials | No generic retry or shared cache; rotation semantics must resolve ambiguous outcomes |
| `POST /v1/questions/{question_id}/answer` | Authenticated durable write | Verify user; server-side grading; durable user+operation idempotency key; payload binding; atomic uniqueness; database authorization; request-size and abuse limits | Do not blindly retry the write; client may safely resolve/replay with the same idempotency key; no cache |
| `GET /v1/attempts/history` | Authenticated private read | Verify user; enforce user scope in query; validate page size/offset; do not expose answer keys | Safe upstream GET retry; private/no-store; never shared-cache |
| `GET /v1/attempts/summary` | Authenticated private aggregate read | Verify user; enforce user scope; bound source rows; validate aggregate input | Safe upstream GET retry; private/no-store; cache only if explicitly user-scoped and invalidated on every new attempt |

**Cross-route baseline:** every route passes through request-ID/security middleware. The deliberately lightweight liveness/readiness/metrics probes bypass normal API admission so they remain responsive during overload. Admission is currently process-local, not a distributed rate limiter. Per-user hint throttling is also process-local. IP/account-wide abuse protection and shared multi-instance quotas remain rollout gaps; do not treat admission control as a substitute for rate limiting.

**Production gate:** configure `METRICS_BEARER_TOKEN` before using `/metrics`. With no token configured, the route must fail closed (404); with a configured token, missing or invalid credentials must be rejected (401). Never keep a public metrics fallback for convenience.

## Definition of done

A backend endpoint is not production-ready until its retry/cache/throttle/idempotency/fallback behavior is explicitly classified, failure-path tests pass, metrics are observable, and multi-instance behavior is tested wherever the control is expected to be global.