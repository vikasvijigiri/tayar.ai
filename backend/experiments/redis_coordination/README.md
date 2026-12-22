# Develop-only Redis coordination prototype

Source: `feat/redis-distributed-coordination`, commit `3848b9f1730f39ecf59aa61cfe56ae5444b17c02`. This is a selective preservation of the standalone injected-client adapter, Lua scripts and seven real Redis integration tests. The old runtime wiring and infrastructure files are **not** merged: they predate today's production Firestore authentication, idempotency and hashed dependency locks.

This prototype is intentionally outside `app/` and is not imported by the application, Render, or backend startup. No Redis provision, runtime dependency, secret, or production route is introduced. Its namespace must start with `test:` or `prototype:`; use a disposable isolated Redis instance only. The metric hook is an optional callback instead of a production metrics import.

## Verification

The ordinary Backend CI can run the dependency-free injected-client contract tests in `backend/tests/test_redis_coordination_prototype.py`. Lua execution, shared-instance semantics, eviction ordering and multi-client locking are exercised by seven separate real Redis tests in this directory. These are not assumed green because the ordinary contract suite passes.

Before running the latter, review and pin the Redis Python client with hashes in an isolated development/test lock and provision a disposable local Redis instance (not production). With the isolated pinned environment active, from `backend/` run:

```bash
TEST_REDIS_URL=redis://127.0.0.1:6379/15 PYTHONPATH=. pytest experiments/redis_coordination/test_integration.py -q
```

No production integration or deployment should occur until:
- The pinned client and Redis server version pass dependency audits and all seven real integration tests with failure injection.
- Circuit breaker transitions are fenced against stale success/failure completions from a prior request; half-open owner token expiry must not allow stale completions to overwrite the current state.
- Cross-replica lease lifetime is proven greater than the bounded provider/hint execution deadline, including retry and cancellation paths, or safe renewal is introduced.
- Cache ownership/eviction and TTL consistency are verified across replicas with identical namespace settings; Redis ACL/TLS, quotas, namespace bounds and operational metrics are validated.
- A separate integration PR reviews current Firestore durable idempotency, failure contracts, and no-Redis startup; production configuration remains explicitly disabled until staging acceptance.

The adapter code has no network setup and receives the Redis client from the caller, so normal imports, unit tests and production deployment do not contact Redis.
