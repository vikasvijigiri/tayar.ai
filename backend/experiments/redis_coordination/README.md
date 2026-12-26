# Isolated Redis coordination prototype

Source: `feat/redis-distributed-coordination`, commit `3848b9f1730f39ecf59aa61cfe56ae5444b17c02`. Selective preservation of the standalone injected-client adapter and tests, hardened in an isolated experiment; source can be synchronized across permanent branches without activating runtime integration. The old runtime wiring and infrastructure files are not merged: they predate current production Firestore authentication, durable idempotency and hashed dependency locks.

The adapter is outside `app/` and is not imported by application startup, Render, or production routes. No Redis service, runtime dependency, secret or production route is introduced. Only a bounded `test:` or `prototype:` namespace is accepted. The metric hook is local observation only; Redis is authoritative for prototype breaker decisions.

## Reproduce isolated acceptance

Redis server 8.8.6 (source archive SHA-256 `ac29d4217892d61b8c49345df7ccea92f7f5dde065f94ad86e2d3a5e6f9d3395`, checked against upstream redis-hashes) and redis-py 8.2.1 are pinned for this test only. Use Python 3.12 on Linux x86_64. Install the isolated lock in a fresh venv; audit it without installing anything into the production backend:

```bash
python -m pip install --require-hashes --only-binary=:all: -r backend/experiments/redis_coordination/requirements-redis-linux-x86_64-py312.lock
python -m pip_audit --require-hashes --disable-pip -r backend/experiments/redis_coordination/requirements-redis-linux-x86_64-py312.lock
bash backend/experiments/redis_coordination/run-local.sh /path/to/verified/redis-server
```

The GitHub Actions Redis prototype acceptance workflow builds the pinned source, audits the lock, runs the suite on its own loopback-only server and uploads JUnit evidence; it fails if any tests are skipped. The script owns the server lifecycle and disables persistence. Do not set the test URL to an existing infrastructure service. The ordinary Backend CI also runs dependency-free mock contract tests.

## Hardening guarantees within the prototype

- Provider admission returns a single-use opaque permit for closed calls and half-open probes. Completions require a matching live permit; stale, duplicate, cancelled, or expired completions cannot reset/open another epoch. A half-open failure immediately reopens the circuit.
- All acquisition APIs require the caller to supply a bounded end-to-end work timeout at least 1,000 ms shorter than the effective lease (including retries and cancellation). The adapter rejects unsafe budgets; caller enforcement of that deadline is necessary in any future application integration. This is not automatic lease renewal.
- AI-slot state retains the longest remaining lease, not the most recent lease, and rejects mixed limits while slots are active. Cache writers reject mismatched TTL/capacity settings within a live namespace. Invalid cache entries are removed by compare-and-delete to avoid deleting a concurrent replacement. Only hint/provider fields are cached.
- Tests cover cross-client and independent-process coordination, rate limits, cache expiry/eviction, stale completions, cancellation, mismatched policies and ACL revocation. Redis errors propagate rather than silently falling back to unconstrained provider calls.
- The test server is loopback-only without TLS; the ACL test proves namespace isolation on that server, not the security of a future hosted Redis service. Source hash verification is integrity verification, not a claim of zero server CVEs.

## Explicit release boundary

This change closes isolated prototype hardening, **not** hosted or production rollout. Before a separate application-integration PR and staging acceptance:

1. Review current provider deadlines and enforce actual timeouts including retries and cancellation in the caller. Verify safe failure behavior and no-Redis startup against current Firestore durable idempotency; do not use Redis as durable storage.
2. Review current Redis server advisories and choose an approved supported patched server. Validate provider ACL/TLS, namespace quotas, memory bounds, eviction policy, and operational metrics with the actual isolated service. No production Redis client or secrets are configured here.
3. Obtain owner approval before provisioning any hosted or paid Redis infrastructure. Keep production configuration disabled and the existing suspended QA service unchanged until separately authorized staging acceptance.

No production change is required to run this prototype.
