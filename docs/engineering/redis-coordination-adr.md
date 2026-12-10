# ADR: Distributed coordination for Tayar.ai API replicas

- Status: adapter implemented with Redis integration tests; provisioning and staged rollout remain gated on an isolated staging Redis endpoint
- Date: 2026-12-10

## Context

The API currently uses process-local hint cache/single-flight locks, per-user hint throttling, AI provider semaphores and circuit breakers. Answer submission idempotency is already backed by the database unique constraint on (user_id, idempotency_key) and duplicate-safe insert/readback; Redis must not replace that durable guarantee.

Process-local controls are correct only for one worker/instance. Running multiple Render instances would multiply per-process limits and permit cache misses, duplicate hint generation and uneven breaker decisions across replicas.

## Proposed contract

Use one managed Redis-compatible service exposed as REDIS_URL with TLS in staging and production. The adapter must be asynchronous, lifecycle-managed, namespaced by environment and schema version, and use bounded connection pools and short operation timeouts.

| Capability | Redis primitive | Required semantics | Failure policy |
|---|---|---|---|
| Verified hint cache | GET / SET EX | Versioned key containing question ID, hint level, verified steps digest, topic and provider/model config; store only validated successful hint payloads; TTL <= 1 hour; payload <= 8 KiB; global cache index capped at 5,000 entries | Cache miss on Redis outage; never serve stale or cross-user data |
| Hint single-flight | SET key token NX PX + compare-and-delete Lua | Random owner token, short lease, bounded wait, lease expiry; losers re-check cache; no lock may block indefinitely | Local lock only in explicitly single-instance mode; otherwise retryable 503 |
| Per-user hint quota | Atomic Lua sliding-window/token-bucket | User ID + endpoint namespace; 10 requests / 60 sec baseline; TTL and bounded cardinality; return Retry-After | Fail closed with 503 when distributed quota is configured but unavailable; do not silently bypass global limits |
| AI provider circuit state | Atomic Redis state + lease for half-open probe | Provider-only keys; bounded failure counter, open-until timestamp and one half-open probe; auth/config errors must not trip breaker | Fail closed for provider call when shared state is unavailable |
| Answer idempotency | PostgreSQL/Supabase unique constraint remains authoritative | Same user/key/payload returns original saved attempt; different payload returns 409; business record remains durable | Redis is not the source of truth |

## Security and operations

- Require rediss:// outside local development; never log the URL or credentials.
- Separate staging and production services and credentials.
- Restrict network access to the API service; rotate credentials and monitor connection exhaustion.
- Use key prefixes tayar:<environment>:v1:<capability>:; no PII, OTP, access token, answer key or raw prompt in keys.
- Keep values bounded; set client connect/socket timeouts; close client at ASGI shutdown.
- Emit low-cardinality cache hit/miss, lock contention, quota rejection, breaker state and Redis error metrics.
- Add Redis integration tests against an ephemeral Redis service in CI and a two-process staging test before enabling multiple API replicas.
- Roll out in shadow mode first: compare local and Redis decisions without changing enforcement; then enable cache, single-flight, quota and breaker independently.
- Keep one API instance until distributed coordination and staging failover tests pass.

## Implementation status

The repository now includes an optional asynchronous Redis adapter for versioned verified-hint caching capped at 5,000 entries, atomic sliding-window quotas, owner-token single-flight locks, shared AI-provider circuit state/half-open probes, and a global AI-provider concurrency cap. The application initializes and closes the Redis client through FastAPI lifespan when REDIS_URL is configured; with REDIS_URL absent, the existing bounded single-instance controls remain active. Backend CI exercises the adapter against an ephemeral Redis 7 service. The production Render service does not yet have REDIS_URL configured, and must remain at one instance.

## Rollout gates

1. Select and provision a managed Redis-compatible service in staging; record retention, region, TLS, backup and monthly cost.
2. Add REDIS_URL to staging only; validate TLS, ACL and connection limits.
3. Implement adapter and atomic scripts with unit + real Redis integration tests.
4. Run two independent API processes and prove shared cache, single-flight, quota and breaker behavior.
5. Inject Redis timeout, disconnect and failover; verify each failure policy.
6. Enable on staging, observe for 48 hours, then separately approve production configuration.
7. Only then increase Render instance count.

## Explicit non-goals

Redis is not a replacement for Supabase/PostgreSQL attempt persistence, authentication, source-verified question records or durable idempotency. Do not store access tokens, OTPs, answer keys or user progress in shared cache.
