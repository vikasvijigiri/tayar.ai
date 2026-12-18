import asyncio
import hmac
import json
import logging
import os
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from hashlib import sha256
from time import monotonic, perf_counter
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import httpx
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse, Response
from starlette.routing import Match

from app.account_lifecycle import router as account_lifecycle_router
from app.ai_cache import validate_generated_result
from app.circuit_breaker import CircuitBreaker
from app.firestore_backend import (
    count_published_questions,
    get_published_questions,
    get_question,
    list_attempts,
    save_attempt,
)
from app.firestore_backend import (
    is_enabled as firestore_enabled,
)
from app.identity import resolve_app_user_id
from app.learner import router as learner_router
from app.resilience import safe_get


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Own shared outbound HTTP pools for the full ASGI application lifetime."""
    try:
        yield
    finally:
        await close_outbound_http_pools()


app = FastAPI(
    title="Tayar.ai Adaptive API",
    version="0.1.0",
    description="Exam-agnostic adaptive learning API; RRB NTPC is the first exam.",
    lifespan=lifespan,
)
app.include_router(learner_router)
app.include_router(account_lifecycle_router)
origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "https://app.tayar.ai").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-Request-ID", "X-Legacy-Supabase-Token"],
    expose_headers=["X-Request-ID", "Retry-After", "WWW-Authenticate"],
)

REQUEST_COUNT = Counter(
    "tayar_http_requests_total",
    "Total HTTP requests handled by Tayar.ai API",
    ["method", "route", "status"],
)
REQUEST_LATENCY = Histogram(
    "tayar_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
API_ADMISSION_REJECTIONS = Counter(
    "tayar_api_admission_rejections_total",
    "Requests rejected because the bounded in-process API admission queue is full",
    ["method", "route"],
)
AI_PROVIDER_REQUESTS = Counter(
    "tayar_ai_provider_requests_total",
    "AI provider completion attempts by provider and outcome",
    ["provider", "outcome"],
)
AI_PROVIDER_LATENCY = Histogram(
    "tayar_ai_provider_request_duration_seconds",
    "AI provider completion latency in seconds",
    ["provider"],
    buckets=(0.1, 0.25, 0.5, 1, 2, 5, 10, 15, 30),
)


logger = logging.getLogger("tayar.api")

# Reuse outbound TCP/TLS connections instead of creating a new pool per request.
# Separate pools retain the endpoint-specific timeout budgets while bounding sockets.
_HTTP_CLIENTS: dict[float, httpx.AsyncClient] = {}
_HTTP_CLIENTS_LOCK = asyncio.Lock()
HTTP_MAX_CONNECTIONS = max(10, min(int(os.getenv("HTTP_MAX_CONNECTIONS", "100")), 500))
HTTP_MAX_KEEPALIVE = max(5, min(int(os.getenv("HTTP_MAX_KEEPALIVE", "20")), HTTP_MAX_CONNECTIONS))
API_MAX_INFLIGHT = max(10, min(int(os.getenv("API_MAX_INFLIGHT_REQUESTS", "100")), 2000))
API_ADMISSION_TIMEOUT = max(0.05, min(float(os.getenv("API_ADMISSION_TIMEOUT_SECONDS", "0.25")), 5.0))
_api_admission = asyncio.Semaphore(API_MAX_INFLIGHT)


@asynccontextmanager
async def pooled_http_client(timeout_seconds: float):
    timeout_key = float(timeout_seconds)
    client = _HTTP_CLIENTS.get(timeout_key)
    if client is None or getattr(client, "is_closed", False):
        async with _HTTP_CLIENTS_LOCK:
            client = _HTTP_CLIENTS.get(timeout_key)
            if client is None or getattr(client, "is_closed", False):
                client = httpx.AsyncClient(
                    timeout=httpx.Timeout(
                        timeout_key,
                        connect=min(5.0, timeout_key),
                        pool=min(2.0, timeout_key),
                    ),
                    limits=httpx.Limits(
                        max_connections=HTTP_MAX_CONNECTIONS,
                        max_keepalive_connections=HTTP_MAX_KEEPALIVE,
                        keepalive_expiry=30.0,
                    ),
                )
                _HTTP_CLIENTS[timeout_key] = client
    yield client


async def close_outbound_http_pools():
    """Close every shared outbound pool; safe to call during ASGI shutdown."""
    clients = list(_HTTP_CLIENTS.values())
    _HTTP_CLIENTS.clear()
    if clients:
        await asyncio.gather(*(client.aclose() for client in clients), return_exceptions=True)



# Single-instance in-memory guardrails for the current low-cost Render deployment.
# Move these to a shared Redis/KV store before running multiple API instances.
HINT_CACHE_TTL_SECONDS = 3600
HINT_CACHE_MAX_ENTRIES = 512
HINT_RATE_LIMIT = 10
HINT_RATE_WINDOW_SECONDS = 60
HINT_RATE_LIMIT_MAX_USERS = 5000
_hint_cache: OrderedDict[str, tuple[float, dict[str, str | None]]] = OrderedDict()
_hint_requests: OrderedDict[str, deque[float]] = OrderedDict()
HINT_LOCK_MAX_ENTRIES = 512
AI_PROVIDER_MAX_CONCURRENCY = 8
AI_PROVIDER_QUEUE_TIMEOUT_SECONDS = 2.0
_ai_provider_semaphore = asyncio.Semaphore(AI_PROVIDER_MAX_CONCURRENCY)


async def _acquire_ai_provider_slot() -> bool:
    """Bound upstream AI concurrency and fail fast when the queue is saturated."""
    try:
        await asyncio.wait_for(
            _ai_provider_semaphore.acquire(),
            timeout=AI_PROVIDER_QUEUE_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        return False
    return True


_hint_locks: OrderedDict[str, asyncio.Lock] = OrderedDict()
# Reservations include holders AND tasks waiting to acquire a lock. A lock with
# waiters must never be evicted just because Lock.locked() is momentarily false.
_hint_lock_refs: dict[str, int] = {}


def _get_hint_lock(key: str) -> asyncio.Lock | None:
    """Reserve a bounded per-key lock until the caller releases its reference."""
    lock = _hint_locks.get(key)
    if lock is not None:
        _hint_locks.move_to_end(key)
        _hint_lock_refs[key] = _hint_lock_refs.get(key, 0) + 1
        return lock
    while len(_hint_locks) >= HINT_LOCK_MAX_ENTRIES:
        idle_key = next(
            (
                item_key
                for item_key, item_lock in _hint_locks.items()
                if _hint_lock_refs.get(item_key, 0) == 0 and not item_lock.locked()
            ),
            None,
        )
        if idle_key is None:
            return None
        del _hint_locks[idle_key]
        _hint_lock_refs.pop(idle_key, None)
    lock = asyncio.Lock()
    _hint_locks[key] = lock
    _hint_lock_refs[key] = 1
    return lock


def _release_hint_lock(key: str, lock: asyncio.Lock) -> None:
    """Release a reservation; remove the entry when no holder or waiter remains."""
    if _hint_locks.get(key) is not lock:
        return
    refs = _hint_lock_refs.get(key, 0)
    if refs <= 1:
        _hint_lock_refs.pop(key, None)
        if not lock.locked():
            _hint_locks.pop(key, None)
    else:
        _hint_lock_refs[key] = refs - 1


HINT_PROMPT_VERSION = "2026-12-01-v1"
HINT_TEMPERATURE = 0.2
HINT_MAX_TOKENS = 500


def _build_hint_cache_key(question_id: str, hint_level: str, steps: list[str], topic: str) -> str:
    """Version hint results by every generation input that can change the answer."""
    provider_order = [
        provider.strip().lower()
        for provider in os.getenv("AI_PROVIDER_ORDER", "groq,gemini,cerebras").split(",")
        if provider.strip().lower() in PROVIDERS
    ]
    provider_models = {
        provider: os.getenv(PROVIDERS[provider][2], PROVIDERS[provider][3])
        for provider in provider_order
    }
    material = {
        "prompt_version": HINT_PROMPT_VERSION,
        "question_id": str(question_id),
        "hint_level": hint_level,
        "steps": steps,
        "topic": topic,
        "provider_order": provider_order,
        "provider_models": provider_models,
        "temperature": HINT_TEMPERATURE,
        "max_tokens": HINT_MAX_TOKENS,
    }
    digest = sha256(json.dumps(material, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return f"v2:{question_id}:{hint_level}:{digest}"


def _get_cached_hint(key: str) -> dict[str, str | None] | None:
    now = monotonic()
    for cached_key, (created_at, _) in list(_hint_cache.items()):
        if now - created_at >= HINT_CACHE_TTL_SECONDS:
            _hint_cache.pop(cached_key, None)
    entry = _hint_cache.get(key)
    if entry is None:
        return None
    _hint_cache.move_to_end(key)
    return entry[1]


def _store_cached_hint(key: str, result: dict[str, str | None]) -> None:
    _hint_cache[key] = (monotonic(), result)
    _hint_cache.move_to_end(key)
    while len(_hint_cache) > HINT_CACHE_MAX_ENTRIES:
        _hint_cache.popitem(last=False)


def _consume_hint_request(user_id: str) -> int | None:
    now = monotonic()
    requests = _hint_requests.get(user_id)
    if requests is None:
        # Keep the per-user rate-limit registry bounded even if account IDs rotate.
        if len(_hint_requests) >= HINT_RATE_LIMIT_MAX_USERS:
            _hint_requests.popitem(last=False)
        requests = deque()
        _hint_requests[user_id] = requests
    else:
        _hint_requests.move_to_end(user_id)
    while requests and now - requests[0] >= HINT_RATE_WINDOW_SECONDS:
        requests.popleft()
    if len(requests) >= HINT_RATE_LIMIT:
        return max(1, int(HINT_RATE_WINDOW_SECONDS - (now - requests[0]) + 0.999))
    requests.append(now)
    return None


@app.middleware("http")
async def observe_requests(request: Request, call_next):
    started = perf_counter()
    try:
        request_id = str(UUID(request.headers.get("X-Request-ID", "")))
    except (ValueError, AttributeError):
        request_id = str(uuid4())
    request.state.request_id = request_id

    # Bounded admission prevents unbounded in-process request queues from exhausting
    # memory and upstream sockets during bursts. Clients receive an explicit retry hint.
    bypass_admission = request.url.path in {"/health", "/health/ready", "/metrics"}
    acquired = False
    overloaded = False
    if not bypass_admission:
        try:
            await asyncio.wait_for(_api_admission.acquire(), timeout=API_ADMISSION_TIMEOUT)
            acquired = True
        except asyncio.TimeoutError:
            overloaded = True
            # Resolve templates before routing; raw URLs allow unbounded labels.
            admission_route = "unmatched"
            for candidate in app.routes:
                match, _ = candidate.matches(request.scope)
                if match == Match.FULL:
                    admission_route = candidate.path
                    break
            API_ADMISSION_REJECTIONS.labels(request.method, admission_route).inc()

    if overloaded:
        response = JSONResponse(
            status_code=503,
            content={"detail": "Service is at capacity. Retry shortly.", "request_id": request_id},
            headers={"Retry-After": "1", "Cache-Control": "no-store"},
        )
    else:
        try:
            response = await call_next(request)
        finally:
            if acquired:
                _api_admission.release()
    duration = perf_counter() - started
    route_obj = request.scope.get("route")
    route = getattr(route_obj, "path", "unmatched")

    if route != "/metrics":
        REQUEST_COUNT.labels(request.method, route, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.method, route).observe(duration)

    response.headers["X-Request-ID"] = request_id
    # Cache only non-sensitive, stable configuration. User-specific content and writes
    # must never be stored by shared proxies or intermediary caches.
    if route == "/v1/config" and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=60"
    elif route.startswith(("/v1/auth/", "/v1/questions", "/v1/attempts", "/v1/ai/")):
        response.headers["Cache-Control"] = "private, no-store"
    else:
        # Never let shared caches retain health, metrics or other non-public API responses.
        response.headers["Cache-Control"] = "no-store"
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if response.status_code == 401:
        response.headers.setdefault("WWW-Authenticate", "Bearer")
    if request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    logger.info(
        "request_id=%s method=%s route=%s status=%s duration_ms=%.2f",
        request_id, request.method, route, response.status_code, duration * 1000,
    )
    return response


class AttemptIn(BaseModel):
    question_id: str
    exam_id: str = "rrb_ntpc"
    topic_id: str
    is_correct: bool
    elapsed_ms: int = Field(ge=0, le=3600000)
    confidence: int | None = Field(default=None, ge=1, le=5)


class HintIn(BaseModel):
    question_id: UUID
    hint_level: Literal["nudge", "method", "steps"] = "nudge"


def _upstream_object(response, detail: str) -> dict:
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=detail) from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=502, detail=detail)
    return payload


def _upstream_list(response, detail: str) -> list[dict]:
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail=detail) from exc
    if not isinstance(payload, list) or any(not isinstance(item, dict) for item in payload):
        raise HTTPException(status_code=502, detail=detail)
    return payload


def _validate_public_questions(rows: list[dict], exam_id: str) -> None:
    """Fail closed if the database returns HTTP 200 with malformed published questions."""
    seen_ids: set[str] = set()
    for row in rows:
        question_id = row.get("id")
        if not isinstance(question_id, str) or not question_id.strip():
            raise HTTPException(status_code=502, detail="Question database returned a question without an ID.")
        if question_id in seen_ids:
            raise HTTPException(status_code=502, detail="Question database returned duplicate question IDs.")
        seen_ids.add(question_id)
        if row.get("exam_id") != exam_id:
            raise HTTPException(status_code=502, detail="Question database returned a question for the wrong exam.")
        if not isinstance(row.get("question_text"), str) or not row["question_text"].strip():
            raise HTTPException(status_code=502, detail="Question database returned empty question wording.")
        options = row.get("options")
        if (
            not isinstance(options, list)
            or len(options) != 4
            or any(not isinstance(option, str) or not option.strip() for option in options)
        ):
            raise HTTPException(status_code=502, detail="Question database returned invalid multiple-choice options.")
        if not isinstance(row.get("source_document"), str) or not row["source_document"].strip():
            raise HTTPException(status_code=502, detail="Question database returned missing source attribution.")
        if not isinstance(row.get("source_page"), (str, int)) or not str(row["source_page"]).strip():
            raise HTTPException(status_code=502, detail="Question database returned missing source-page attribution.")


def _validate_attempt_rows(rows: list[dict], require_history_details: bool = False) -> None:
    """Validate database attempt rows before analytics/history code can misreport or crash."""
    for row in rows:
        if not isinstance(row.get("question_id"), str) or not row["question_id"].strip():
            raise HTTPException(status_code=502, detail="Attempt database returned an attempt without a question ID.")
        if type(row.get("is_correct")) is not bool:
            raise HTTPException(status_code=502, detail="Attempt database returned an invalid correctness value.")
        elapsed = row.get("elapsed_ms")
        if type(elapsed) is not int or elapsed < 0:
            raise HTTPException(status_code=502, detail="Attempt database returned an invalid elapsed time.")
        question = row.get("questions")
        if question is not None and not isinstance(question, dict):
            raise HTTPException(status_code=502, detail="Attempt database returned invalid question metadata.")
        if require_history_details:
            if row.get("answer_given") not in {"A", "B", "C", "D"}:
                raise HTTPException(status_code=502, detail="Attempt history returned an invalid submitted answer.")
            if not isinstance(row.get("created_at"), str) or not row["created_at"].strip():
                raise HTTPException(status_code=502, detail="Attempt history returned an invalid timestamp.")
            if not isinstance(question, dict):
                raise HTTPException(status_code=502, detail="Attempt history is missing question metadata.")
            if not isinstance(question.get("question_text"), str) or not question["question_text"].strip():
                raise HTTPException(status_code=502, detail="Attempt history returned empty question wording.")
            if not isinstance(question.get("source_document"), str) or not question["source_document"].strip():
                raise HTTPException(status_code=502, detail="Attempt history is missing source attribution.")
            if not isinstance(question.get("source_page"), (str, int)) or not str(question["source_page"]).strip():
                raise HTTPException(status_code=502, detail="Attempt history is missing source-page attribution.")
            topic = question.get("topics")
            if topic is not None and not isinstance(topic, dict):
                raise HTTPException(status_code=502, detail="Attempt history returned invalid topic metadata.")


@app.get("/", include_in_schema=False)
def root():
    """Return a safe service banner for generic platform probes."""
    return {"status": "ok", "service": "tayar-ai-api", "version": app.version}


@app.get("/health")
def health():
    return {"status": "ok", "service": "tayar-ai-api", "version": app.version}


@app.get("/health/identity", include_in_schema=False)
def staging_identity():
    """Read-only candidate identity; disabled outside explicitly configured staging."""
    if os.getenv("APP_ENVIRONMENT") != "staging":
        raise HTTPException(404, "Not found.")
    revision = os.getenv("RENDER_GIT_COMMIT", "")
    if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise HTTPException(503, "Staging revision unavailable.")
    return JSONResponse(
        {"environment": "staging", "revision": revision},
        headers={"Cache-Control": "no-store"},
    )


@app.get("/metrics", include_in_schema=False)
def metrics(authorization: str | None = Header(default=None)):
    # Fail closed: metrics remain disabled until a dedicated scraper token is configured.
    expected_token = os.getenv("METRICS_BEARER_TOKEN", "").strip()
    if not expected_token:
        raise HTTPException(status_code=404, detail="Metrics endpoint is disabled.")
    if not hmac.compare_digest(authorization or "", f"Bearer {expected_token}"):
        raise HTTPException(status_code=401, detail="Metrics bearer token required.")
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/health/ready")
async def readiness():
    """Readiness probe for configured backend dependencies; never returns secret values."""
    if firestore_enabled():
        try:
            from app.firestore_backend import get_published_questions
            questions = await get_published_questions(exam_id="rrb_ntpc", limit=1)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail={"status": "not_ready", "dependencies": {"firestore": "unavailable"}},
            ) from exc
        if not isinstance(questions, list) or any(not isinstance(q, dict) or q.get("exam_id") != "rrb_ntpc" or not q.get("id") for q in questions):
            raise HTTPException(503, detail={"status": "not_ready", "dependencies": {"question_bank": "invalid_response"}})
        if not questions:
            raise HTTPException(
                status_code=503,
                detail={"status": "not_ready", "dependencies": {"question_bank": "empty"}},
            )
        return {
            "status": "ready",
            "dependencies": {
                "firestore": "connected",
                "question_bank": "available",
                "ai_provider_configured": any(
                    os.getenv(key) for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "CEREBRAS_API_KEY")
                ),
            },
        }
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not anon_key or not service_key:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "dependencies": {"supabase": "missing_configuration"},
            },
        )

    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    try:
        async with pooled_http_client(5.0) as client:
            exam_response = await safe_get(client,
                f"{base_url}/rest/v1/exams",
                params={"select": "id", "id": "eq.rrb_ntpc", "limit": "1"},
                headers=headers,
            )
            if exam_response.status_code >= 400:
                raise HTTPException(
                    status_code=503,
                    detail={"status": "not_ready", "dependencies": {"supabase": "unavailable"}},
                )
            try:
                exams = exam_response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                raise HTTPException(
                    status_code=503,
                    detail={"status": "not_ready", "dependencies": {"supabase": "invalid_response"}},
                ) from exc
            if not isinstance(exams, list) or not any(
                isinstance(row, dict) and row.get("id") == "rrb_ntpc" for row in exams
            ):
                raise HTTPException(
                    status_code=503,
                    detail={"status": "not_ready", "dependencies": {"supabase": "exam_not_seeded"}},
                )

            question_response = await safe_get(client,
                f"{base_url}/rest/v1/questions",
                params={
                    "select": "id",
                    "exam_id": "eq.rrb_ntpc",
                    "active": "eq.true",
                    "source_verified": "eq.true",
                    "limit": "1",
                },
                headers=headers,
            )
            if question_response.status_code >= 400:
                raise HTTPException(
                    status_code=503,
                    detail={"status": "not_ready", "dependencies": {"question_bank": "unavailable"}},
                )
            try:
                published_questions = question_response.json()
            except (ValueError, json.JSONDecodeError) as exc:
                raise HTTPException(
                    status_code=503,
                    detail={"status": "not_ready", "dependencies": {"question_bank": "invalid_response"}},
                ) from exc
            if not isinstance(published_questions, list) or not any(
                isinstance(question, dict) and question.get("id") for question in published_questions
            ):
                raise HTTPException(
                    status_code=503,
                    detail={"status": "not_ready", "dependencies": {"question_bank": "empty"}},
                )
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=503,
            detail={"status": "not_ready", "dependencies": {"supabase": "unreachable"}},
        ) from exc

    return {
        "status": "ready",
        "dependencies": {
            "supabase": "connected",
            "question_bank": "available",
            "ai_provider_configured": any(
                os.getenv(key) for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "CEREBRAS_API_KEY")
            ),
        },
    }


@app.post("/v1/auth/onboard", responses={401: {}, 422: {}, 502: {}, 503: {}})
async def onboard_firebase_account(request: Request):
    """Explicitly provision a new learner; never infer identity from request data."""
    from app.firebase_auth import (
        FirebaseAuthConfigurationError,
        FirebaseTokenError,
        verify_firebase_id_token,
    )

    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "Bearer access token required.", headers={"WWW-Authenticate": "Bearer"})
    if os.getenv("FIREBASE_AUTH_ENABLED", "false").strip().lower() not in {"true", "1", "yes"}:
        raise HTTPException(503, "Authentication service is temporarily unavailable.")
    try:
        raw = await request.body()
        if raw and json.loads(raw) != {}:
            raise ValueError("Invalid body")
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(422, "Invalid onboarding request.") from exc
    try:
        claims = await asyncio.to_thread(verify_firebase_id_token, token.strip(), check_revoked=True)
    except FirebaseTokenError as exc:
        raise HTTPException(401, "Invalid or expired access token.", headers={"WWW-Authenticate": "Bearer"}) from exc
    except FirebaseAuthConfigurationError as exc:
        raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc
    if firestore_enabled():
        try:
            from app.firestore_backend import ensure_user
            learner = await ensure_user(claims["uid"])
        except PermissionError as exc:
            raise HTTPException(403, "Account access restricted.") from exc
        except Exception as exc:
            raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc
        if not isinstance(learner, dict) or learner.get("id") != claims["uid"]:
            raise HTTPException(502, "Firebase learner identity is invalid.")
        return JSONResponse({"learner_id": claims["uid"]}, headers={"Cache-Control": "no-store"})
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not service_key:
        raise HTTPException(503, "Authentication service is temporarily unavailable.")
    try:
        async with pooled_http_client(12.0) as client:
            from app.identity_tombstone import configured_fingerprint
            guarded = configured_fingerprint("firebase", claims["uid"])
            rpc_name = "provision_firebase_identity_guarded" if guarded else "provision_firebase_identity"
            rpc_payload = {"p_firebase_subject": claims["uid"]}
            if guarded:
                rpc_payload.update({"p_subject_fingerprint": guarded[1], "p_key_version": guarded[0]})
            response = await client.post(
                f"{base_url}/rest/v1/rpc/{rpc_name}",
                headers={"apikey": service_key, "Authorization": f"Bearer {service_key}"},
                json=rpc_payload,
            )
            if response.status_code == 403:
                try:
                    error = response.json()
                except ValueError:
                    error = None
                if isinstance(error, dict) and error.get("code") == "PT403":
                    raise HTTPException(403, "Account access restricted.")
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc
    try:
        learner_id = str(UUID(response.json()))
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(502, "Firebase identity mapping is invalid.") from exc
    return JSONResponse({"learner_id": learner_id}, headers={"Cache-Control": "no-store"})


@app.post("/v1/auth/link")
async def link_firebase_account(request: Request):
    """Link a verified Firebase identity to the currently authenticated legacy account."""
    from app.firebase_auth import (
        FirebaseAuthConfigurationError,
        FirebaseTokenError,
        verify_firebase_id_token,
    )
    from app.identity import lookup_app_user_id, verify_legacy_supabase_user
    scheme, _, firebase_token = request.headers.get("authorization", "").partition(" ")
    legacy_token = request.headers.get("x-legacy-supabase-token", "").strip()
    if scheme.lower() != "bearer" or not firebase_token.strip() or not legacy_token:
        raise HTTPException(status_code=401, detail="Firebase bearer token and legacy Supabase session are both required.")
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not anon_key or not service_key:
        raise HTTPException(status_code=503, detail="Account linking is not configured.")
    try:
        claims = await asyncio.to_thread(verify_firebase_id_token, firebase_token.strip(), check_revoked=True)
    except FirebaseAuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail="Firebase authentication is not configured.") from exc
    except FirebaseTokenError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired Firebase ID token.") from exc
    try:
        async with pooled_http_client(12.0) as client:
            legacy_user_id = await verify_legacy_supabase_user(client, legacy_token, base_url, anon_key)
            expected_id = await lookup_app_user_id(client, base_url, service_key, "supabase", legacy_user_id)
            admin_headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
            response = await client.post(
                f"{base_url}/rest/v1/rpc/link_firebase_identity",
                headers={**admin_headers, "Content-Type": "application/json"},
                json={"p_supabase_subject": legacy_user_id, "p_firebase_subject": claims["uid"]},
            )
            if response.status_code in (400, 409):
                raise HTTPException(status_code=409, detail="These sign-in accounts are already linked to different learner profiles.")
            if response.status_code == 403:
                try:
                    error = response.json()
                except ValueError:
                    error = None
                if isinstance(error, dict) and error.get("code") == "PT403":
                    raise HTTPException(403, "Account access restricted.")
            if response.status_code in (401, 403):
                raise HTTPException(status_code=503, detail="Account linking database permissions are not configured.")
            response.raise_for_status()
            try:
                linked_user_id = response.json()
            except ValueError as exc:
                raise HTTPException(status_code=502, detail="Account linking returned an invalid response.") from exc
            try:
                linked_user_id = str(UUID(linked_user_id))
                if linked_user_id != expected_id:
                    raise ValueError("Mapping mismatch")
            except (ValueError, TypeError, AttributeError) as exc:
                raise HTTPException(502, "Account linking could not confirm the learner profile.") from exc
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail="Account linking database request failed.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Account linking service is temporarily unreachable.") from exc
    return {"linked": True, "learner_id": linked_user_id}


@app.get("/v1/config")
def config():
    return {
        "supported_exams": [
            {"id": "rrb_ntpc", "name": "RRB NTPC", "status": "published"},
            {"id": "ssc_cgl", "name": "SSC CGL", "status": "catalogue"},
            {"id": "ssc_chsl", "name": "SSC CHSL", "status": "catalogue"},
        ],
        "adaptive_metrics": [
            "overall_accuracy",
            "last_5_accuracy",
            "weakness",
            "retention",
            "time_efficiency",
        ],
        "ai_enabled": any(
            os.getenv(k) for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "CEREBRAS_API_KEY")
        ),
        "data_backend": os.getenv("DATA_BACKEND", "firestore").strip().lower(),
        "firebase_project_id": os.getenv("FIREBASE_PROJECT_ID", "").strip(),
        "learner_services_enabled": os.getenv("LEARNER_SERVICES_ENABLED", "false").lower() == "true",
    }


@app.get("/v1/courses")
def courses_catalog():
    """Public, cacheable course catalog used by Home and Learn surfaces.

    A course is only marked published when its verified question bank is live;
    the client must not imply that a catalogue card is practice-ready otherwise.
    """
    return {
        "schema_version": "courses.v1",
        "courses": [
            {
                "id": "rrb_ntpc",
                "title": "RRB NTPC",
                "subtitle": "Quantitative aptitude",
                "description": "Source-verified practice for railway exam preparation.",
                "status": "published",
                "question_count": 50,
                "image_key": "study-notes",
            },
            {
                "id": "ssc_cgl",
                "title": "SSC CGL",
                "subtitle": "Build your foundation",
                "description": "The verified SSC CGL learning path is being prepared.",
                "status": "catalogue",
                "question_count": 0,
                "image_key": "newspaper",
            },
            {
                "id": "ssc_chsl",
                "title": "SSC CHSL",
                "subtitle": "Beginner-friendly path",
                "description": "A verified SSC CHSL question bank is coming soon.",
                "status": "catalogue",
                "question_count": 0,
                "image_key": "reasoning",
            },
        ],
    }


@app.get("/v1/today")
async def today_home(request: Request, exam_id: Literal["rrb_ntpc"] = "rrb_ntpc"):
    """Return one authenticated, learner-scoped read model for Today."""
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer access token required.")
    if not firestore_enabled():
        raise HTTPException(status_code=503, detail="Today service requires the Firestore backend.")

    try:
        user_id = await resolve_app_user_id(None, token, "", "", "")
        attempts = await list_attempts(user_id=user_id, limit=200)
        rows: list[dict] = []
        unique_ids = list(dict.fromkeys(str(attempt.get("question_id")) for attempt in attempts))
        questions_by_id = {}
        for offset in range(0, len(unique_ids), 10):
            batch = unique_ids[offset:offset + 10]
            questions_by_id.update(zip(batch, await asyncio.gather(*(get_question(qid) for qid in batch)), strict=True))
        for attempt in attempts:
            question = questions_by_id.get(str(attempt.get("question_id")))
            if not question or question.get("exam_id") != exam_id:
                continue
            rows.append({
                **attempt,
                "questions": {
                    "topic_id": question.get("topic_id"),
                    "topics": {"name": question.get("topic_name"), "slug": question.get("topic_id")},
                },
            })
        summary = summarize_attempt_rows(rows)
        question_count = await count_published_questions(exam_id=exam_id)
        active_session = None
        if os.getenv("LEARNER_SERVICES_ENABLED", "false").lower() == "true":
            from app.firestore_backend import list_practice_sessions

            sessions = await list_practice_sessions(user_id=user_id, limit=20)
            current = datetime.now(timezone.utc)
            active_session = next((session for session in sessions if session.get("exam_id") == exam_id
                                   and not session.get("completed_at") and isinstance(session.get("expires_at"), datetime)
                                   and session["expires_at"].tzinfo is not None and session["expires_at"] > current), None)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Today service is temporarily unavailable.") from exc

    now = datetime.now(timezone.utc)
    learner_today = now.astimezone(ZoneInfo("Asia/Kolkata")).date()
    today_count = 0
    for attempt in rows:
        created_at = attempt.get("created_at")
        if isinstance(created_at, datetime):
            timestamp = created_at if created_at.tzinfo else created_at.replace(tzinfo=timezone.utc)
            if timestamp.astimezone(ZoneInfo("Asia/Kolkata")).date() == learner_today:
                today_count += 1

    target_questions = 10
    completed_questions = min(today_count, target_questions)
    weakest = summary.get("weakest_topic")
    recommendation = {
        "type": "weak_topic" if weakest else "baseline",
        "topic_id": weakest.get("slug") if weakest else None,
        "title": f"Strengthen {weakest['topic']}" if weakest else "Build your baseline",
        "detail": f"{weakest['accuracy_pct']}% accuracy across {weakest['attempts']} attempts" if weakest else "Start with a short verified practice set",
        "action": "start_revision" if weakest else "start_practice",
    }
    return {
        "schema_version": "today.v1",
        "exam": {"id": exam_id, "name": "RRB NTPC"},
        "goal": {
            "target_questions": target_questions,
            "completed_questions": completed_questions,
            "progress_pct": round(completed_questions * 100 / target_questions),
            "streak_days": 0,
            "timezone": "Asia/Kolkata",
        },
        "primary_action": {
            "type": "continue_practice" if active_session else "start_practice",
            "label": "Resume saved practice" if active_session else "Open practice",
            "reason": "Continue your active saved session" if active_session else "Work toward today’s practice goal",
            "session_id": active_session["id"] if active_session else None,
        },
        "recommendation": recommendation,
        "revision": {"due_count": 0, "oldest_due_at": None, "available": False},
        "metrics": {
            "overall_accuracy_pct": summary.get("overall_accuracy_pct"),
            "last_5_accuracy_pct": summary.get("last_5_accuracy_pct"),
            "total_attempts": summary.get("total_attempts", 0),
        },
        "content": {
            "verified_question_count": question_count,
            "bank_version": "rrb_ntpc.v1",
            "updated_at": None,
        },
        "generated_at": now.isoformat(),
    }


@app.post("/v1/attempts/preview")
def preview_attempt(payload: AttemptIn):
    """Non-persistent developer preview; disabled unless explicitly enabled."""
    if os.getenv("ENABLE_ATTEMPT_PREVIEW", "false").strip().lower() not in {"1", "true", "yes"}:
        raise HTTPException(status_code=404, detail="Not found.")
    return {
        "accepted": True,
        "persisted": False,
        "attempt": payload.model_dump(),
        "note": "Preview only; this attempt was not saved.",
    }


PROVIDERS = {
    "groq": (
        "GROQ_API_KEY",
        "https://api.groq.com/openai/v1/chat/completions",
        "GROQ_MODEL",
        "llama-3.3-70b-versatile",
    ),
    "gemini": (
        "GEMINI_API_KEY",
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "GEMINI_MODEL",
        "gemini-2.0-flash",
    ),
    "cerebras": (
        "CEREBRAS_API_KEY",
        "https://api.cerebras.ai/v1/chat/completions",
        "CEREBRAS_MODEL",
        "llama3.1-8b",
    ),
}

AI_CIRCUIT_FAILURE_THRESHOLD = max(
    1, min(int(os.getenv("AI_CIRCUIT_FAILURE_THRESHOLD", "3")), 10)
)
AI_CIRCUIT_RECOVERY_SECONDS = max(
    1.0, min(float(os.getenv("AI_CIRCUIT_RECOVERY_SECONDS", "30")), 300.0)
)
AI_PROVIDER_CIRCUIT_BREAKERS = {
    provider: CircuitBreaker(
        failure_threshold=AI_CIRCUIT_FAILURE_THRESHOLD,
        recovery_timeout_seconds=AI_CIRCUIT_RECOVERY_SECONDS,
    )
    for provider in PROVIDERS
}


async def provider_completion(provider: str, system_prompt: str, user_prompt: str) -> str:
    key_env, url, model_env, default_model = PROVIDERS[provider]
    key = os.getenv(key_env)
    if not key:
        raise RuntimeError(f"{provider} not configured")
    body = {
        "model": os.getenv(model_env, default_model),
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": HINT_TEMPERATURE,
        "max_tokens": HINT_MAX_TOKENS,
    }
    started = perf_counter()
    try:
        async with pooled_http_client(15.0) as client:
            response = await client.post(
                url, json=body, headers={"Authorization": f"Bearer {key}"}
            )
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, dict):
            raise RuntimeError("AI provider returned an invalid response object")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise RuntimeError("AI provider returned no completion choices")
        message = choices[0].get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError("AI provider returned empty or malformed completion content")
        AI_PROVIDER_REQUESTS.labels(provider, "success").inc()
        return content.strip()
    except Exception:
        AI_PROVIDER_REQUESTS.labels(provider, "error").inc()
        raise
    finally:
        AI_PROVIDER_LATENCY.labels(provider).observe(perf_counter() - started)


@app.post("/v1/ai/hint")
async def get_hint(payload: HintIn, request: Request):
    """Generate a hint only from the verified solution stored server-side."""
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer access token required.")
    try:
        user_id = await resolve_app_user_id(None, token, "", "", "") if firestore_enabled() else None
        if firestore_enabled():
            question = await get_question(str(payload.question_id))
            if not question:
                raise HTTPException(status_code=404, detail="Verified question not found.")
            steps = question.get("solution_steps") or []
            topic = str(question.get("topic_name") or question.get("topic_id") or "RRB NTPC")
        else:
            base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
            anon_key = os.getenv("SUPABASE_ANON_KEY", "")
            service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
            if not base_url or not anon_key or not service_key:
                raise HTTPException(status_code=503, detail="Verified solution service is not configured.")
            headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
            async with pooled_http_client(12.0) as client:
                user_id = await resolve_app_user_id(client, token, base_url, anon_key, service_key)
                question_response = await safe_get(client, f"{base_url}/rest/v1/questions", params={
                    "select": "solution_steps,topic_id", "id": f"eq.{payload.question_id}",
                    "active": "eq.true", "source_verified": "eq.true", "limit": "1"}, headers=headers)
                question_response.raise_for_status()
                matches = _upstream_list(question_response, "Verified question service returned invalid question data.")
                if not matches:
                    raise HTTPException(status_code=404, detail="Verified question not found.")
                question = matches[0]
                steps = question.get("solution_steps") or []
                topic = str(question.get("topic_id") or "RRB NTPC")
        if not isinstance(steps, list) or any(not isinstance(step, str) or not step.strip() for step in steps):
            raise HTTPException(status_code=502, detail="Verified solution service returned invalid solution steps.")
        if not steps:
            return {"hint": "A verified solution is not available for this question yet.", "provider": None}
    except HTTPException:
        raise
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Verified solution lookup failed.")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Verified solution service is temporarily unreachable.")
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Verified solution service returned an invalid response.") from exc
    except Exception as exc:
        raise HTTPException(503, "Verified solution service is temporarily unavailable.") from exc

    cache_key = _build_hint_cache_key(str(payload.question_id), payload.hint_level, steps, topic)
    # Reserve the lock before awaiting it so queued waiters cannot lose their lock.
    lock = _get_hint_lock(cache_key)
    if lock is None:
        raise HTTPException(
            status_code=503,
            detail="Hint service is busy. Try again shortly.",
            headers={"Retry-After": "5"},
        )
    try:
        async with lock:
            cached = _get_cached_hint(cache_key)
            if cached is not None:
                return cached

            retry_after = _consume_hint_request(str(user_id))
            if retry_after is not None:
                raise HTTPException(
                    status_code=429,
                    detail="Hint rate limit reached. Try again shortly.",
                    headers={"Retry-After": str(retry_after)},
                )

            order = [
                p.strip().lower()
                for p in os.getenv("AI_PROVIDER_ORDER", "groq,gemini,cerebras").split(",")
            ]
            system = (
                "You are a careful exam tutor. Never invent or change an answer key. "
                "Use only the supplied server-stored verified solution steps. If insufficient, say a verified solution is needed. "
                "Do not state an answer key unless it is explicitly present in the supplied steps. Be concise."
            )
            user = (
                f"Topic: {topic}\nHint level: {payload.hint_level}\n"
                f"Stored verified solution steps: {steps}\n"
                "Give a useful hint based only on this information."
            )
            errors = []
            for provider in order:
                if provider not in PROVIDERS or not os.getenv(PROVIDERS[provider][0]):
                    continue
                breaker = AI_PROVIDER_CIRCUIT_BREAKERS[provider]
                if not breaker.allow_request(provider):
                    errors.append(f"{provider}: CircuitOpen")
                    continue
                if not await _acquire_ai_provider_slot():
                    breaker.release_probe(provider)
                    raise HTTPException(
                        status_code=503,
                        detail="AI hint service is busy. Try again shortly.",
                        headers={"Retry-After": "5"},
                    )
                probe_completed = False
                try:
                    try:
                        hint_text = await provider_completion(provider, system, user)
                    except Exception as exc:
                        breaker.record_failure(provider)
                        probe_completed = True
                        errors.append(f"{provider}: {type(exc).__name__}")
                        continue
                    breaker.record_success(provider)
                    probe_completed = True
                    # Validate before caching or returning provider output. This
                    # keeps a malformed/provider-leaked grading field out of the
                    # learner-facing cache boundary.
                    result = validate_generated_result({"provider": provider, "hint": hint_text})
                    _store_cached_hint(cache_key, result)
                    return result
                finally:
                    if not probe_completed:
                        breaker.release_probe(provider)
                    _ai_provider_semaphore.release()
            if errors:
                raise HTTPException(
                    status_code=503,
                    detail={"message": "AI providers unavailable", "providers": errors},
                )
            raise HTTPException(status_code=503, detail="No AI provider configured.")
    finally:
        _release_hint_lock(cache_key, lock)


class RefreshCredentials(BaseModel):
    refresh_token: str = Field(min_length=10, max_length=4096)


@app.post("/v1/auth/refresh")
async def auth_refresh(payload: RefreshCredentials):
    """Rotate a Supabase refresh token without exposing provider keys to the app."""
    if firestore_enabled():
        raise HTTPException(status_code=410, detail="Firebase sessions refresh natively on the client.")
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    if not base_url or not anon_key:
        raise HTTPException(status_code=503, detail="Supabase authentication is not configured.")
    try:
        async with pooled_http_client(12.0) as client:
            response = await client.post(
                f"{base_url}/auth/v1/token?grant_type=refresh_token",
                headers={"apikey": anon_key, "Content-Type": "application/json"},
                json={"refresh_token": payload.refresh_token},
            )
        if response.status_code in (400, 401):
            raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After", "30")
            raise HTTPException(
                status_code=503,
                detail="Authentication provider is rate limiting requests. Retry shortly.",
                headers={"Retry-After": retry_after},
            )
        if response.status_code >= 500:
            raise HTTPException(status_code=502, detail="Authentication provider is temporarily unavailable.")
        if response.status_code >= 300:
            raise HTTPException(status_code=502, detail="Authentication provider rejected the refresh request.")
        try:
            result = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=502, detail="Authentication provider returned an invalid response.") from exc
        if (not isinstance(result, dict)
            or not isinstance(result.get("access_token"), str) or not result.get("access_token")
            or not isinstance(result.get("refresh_token"), str) or not result.get("refresh_token")):
            raise HTTPException(status_code=502, detail="Authentication provider returned an incomplete session.")
        return result
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Authentication provider is temporarily unreachable.")
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Authentication provider returned an invalid response.") from exc


class QuestionAnswerIn(BaseModel):
    answer_given: Literal["A", "B", "C", "D"]
    elapsed_ms: int = Field(ge=0, le=3600000)
    confidence: int | None = Field(default=None, ge=1, le=5)


def choose_question_strategy(weakest_topic: dict | None, topic_question_count: int, limit: int) -> tuple[str, str]:
    if not weakest_topic:
        return "baseline", "baseline_not_established"
    if topic_question_count >= limit:
        return "weak_topic_focus", "sufficient_verified_topic_coverage"
    return "mixed_baseline", "insufficient_verified_questions_for_full_set"


@app.get("/v1/questions")
async def list_verified_questions(
    request: Request,
    exam_id: Literal["rrb_ntpc"] = "rrb_ntpc",
    limit: int = Query(default=10, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
):
    """Return only active, source-verified questions and optionally focus on a weak topic."""
    if firestore_enabled():
        authorization = request.headers.get("authorization", "").strip()
        user_id = None
        if authorization:
            scheme, _, supplied = authorization.partition(" ")
            if scheme.lower() != "bearer" or not supplied.strip():
                raise HTTPException(401, "A valid Bearer access token is required.")
            user_id = await resolve_app_user_id(None, supplied.strip(), "", "", "")
        try:
            questions = await get_published_questions(exam_id=exam_id, limit=limit, offset=offset)
        except ValueError as exc:
            raise HTTPException(422, "Invalid question request.") from exc
        except Exception as exc:
            raise HTTPException(503, "Question database is temporarily unavailable.") from exc
        public_fields = ("id", "exam_id", "topic_id", "question_text", "options",
                         "source_document", "source_page", "difficulty", "syllabus_weight")
        try:
            total_count = await count_published_questions(exam_id=exam_id)
        except Exception as exc:
            raise HTTPException(503, "Question database is temporarily unavailable.") from exc
        if type(total_count) is not int or total_count < 0:
            raise HTTPException(502, "Question database returned invalid count metadata.")
        if not isinstance(questions, list) or any(not isinstance(q, dict) for q in questions):
            raise HTTPException(502, "Question database returned invalid records.")
        _validate_public_questions(questions, exam_id)
        strategy, reason, focus_topic = "baseline", "baseline_not_established", None
        if user_id is not None:
            try:
                attempts = await list_attempts(user_id=user_id, limit=200)
                _validate_attempt_rows(attempts)
                history = []
                for qid in dict.fromkeys(row["question_id"] for row in attempts):
                    item = await get_question(qid)
                    if item and item.get("exam_id") == exam_id:
                        history.extend({**row, "questions": {"topic_id": item.get("topic_id"),
                            "topics": {"name": item.get("topic_name"), "slug": item.get("topic_id")}}}
                            for row in attempts if row["question_id"] == qid)
                focus_topic = summarize_attempt_rows(history).get("weakest_topic")
                if focus_topic:
                    focused_count = await count_published_questions(exam_id=exam_id, topic_id=focus_topic["slug"])
                    strategy, reason = choose_question_strategy(focus_topic, focused_count, limit + offset)
                    if strategy == "weak_topic_focus":
                        questions = await get_published_questions(exam_id=exam_id, limit=limit, offset=offset, topic_id=focus_topic["slug"])
                        _validate_public_questions(questions, exam_id)
                        total_count = focused_count
            except HTTPException:
                raise
            except Exception as exc:
                raise HTTPException(503, "Adaptive question service is temporarily unavailable.") from exc
        return {"exam_id": exam_id, "questions": [{k: q[k] for k in public_fields if k in q} for q in questions],
                "limit": limit, "offset": offset, "total_count": total_count,
                "strategy": strategy, "strategy_reason": reason,
                "focus_topic": focus_topic}
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not service_key:
        raise HTTPException(status_code=503, detail="Verified question service is not configured.")

    authorization = request.headers.get("authorization", "").strip()
    token = ""  # nosec B105 - empty optional authorization sentinel, not a credential
    if authorization:
        scheme, _, supplied_token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not supplied_token.strip():
            raise HTTPException(status_code=401, detail="A valid Bearer access token is required.")
        if not anon_key:
            raise HTTPException(status_code=503, detail="Authentication is not configured.")
        token = supplied_token.strip()

    admin_headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    strategy = "baseline"
    strategy_reason = "baseline_not_established"
    focus_topic = None
    focus_topic_id = None

    try:
        async with pooled_http_client(12.0) as client:
            if token:
                user_id = await resolve_app_user_id(client, token, base_url, anon_key, service_key)
    

                history_response = await safe_get(client,
                    f"{base_url}/rest/v1/attempts",
                    params={
                        "select": "is_correct,elapsed_ms,created_at,question_id,questions!inner(exam_id,topic_id,topics(name,slug))",
                        "user_id": f"eq.{user_id}",
                    "questions.exam_id": f"eq.{exam_id}",
                        "order": "created_at.desc",
                        # Bound adaptive history reads; recent performance drives the current practice strategy.
                        "limit": "200",
                    },
                    headers=admin_headers,
                )
                history_response.raise_for_status()
                history_rows = _upstream_list(history_response, "Attempt history service returned invalid data.")
                _validate_attempt_rows(history_rows)
                summary = summarize_attempt_rows(history_rows)
                focus_topic = summary.get("weakest_topic")
                if focus_topic:
                    topic_response = await safe_get(client,
                        f"{base_url}/rest/v1/topics",
                        params={
                            "select": "id",
                            "exam_id": f"eq.{exam_id}",
                            "slug": f"eq.{focus_topic['slug']}",
                            "limit": "1",
                        },
                        headers=admin_headers,
                    )
                    topic_response.raise_for_status()
                    topics = _upstream_list(topic_response, "Topic service returned invalid data.")
                    if topics:
                        focus_topic_id = topics[0].get("id")
                if focus_topic_id:
                    count_response = await safe_get(client,
                        f"{base_url}/rest/v1/questions",
                        params={
                            "select": "id",
                            "exam_id": f"eq.{exam_id}",
                            "topic_id": f"eq.{focus_topic_id}",
                            "source_verified": "eq.true",
                            "active": "eq.true",
                            "limit": "1",
                        },
                        headers={**admin_headers, "Prefer": "count=exact"},
                    )
                    count_response.raise_for_status()
                    content_range = count_response.headers.get("content-range", "")
                    try:
                        topic_question_count = int(content_range.rsplit("/", 1)[1])
                    except (IndexError, ValueError):
                        topic_question_count = 0
                    strategy, strategy_reason = choose_question_strategy(
                        focus_topic, topic_question_count, limit
                    )
                    if strategy != "weak_topic_focus":
                        focus_topic_id = None

            params = {
                "select": "id,exam_id,topic_id,question_text,options,source_document,source_page,difficulty,syllabus_weight",
                "exam_id": f"eq.{exam_id}",
                "source_verified": "eq.true",
                "active": "eq.true",
                "order": "id.asc",
                "limit": str(limit),
                "offset": str(offset),
            }
            if focus_topic_id and strategy == "weak_topic_focus":
                params["topic_id"] = f"eq.{focus_topic_id}"
            response = await safe_get(client,
                f"{base_url}/rest/v1/questions",
                params=params,
                headers={**admin_headers, "Prefer": "count=exact"},
            )
            if response.status_code >= 500:
                raise HTTPException(status_code=502, detail="Question database is temporarily unavailable.")
            response.raise_for_status()
            questions = _upstream_list(response, "Question database returned invalid question data.")
            _validate_public_questions(questions, exam_id)
            content_range = getattr(response, "headers", {}).get("content-range", "")
            try:
                # The adaptive client relies on the true published-bank size. Never
                # silently substitute the current page length for a failed count.
                total_count = int(content_range.rsplit("/", 1)[1])
            except (IndexError, ValueError) as exc:
                raise HTTPException(
                    status_code=502,
                    detail="Question database returned an unverifiable question count.",
                ) from exc
            if total_count < len(questions) or (not questions and offset < total_count):
                raise HTTPException(
                    status_code=502,
                    detail="Question database returned inconsistent question-count metadata.",
                )

        public_fields = (
            "id", "exam_id", "topic_id", "question_text", "options",
            "source_document", "source_page", "difficulty", "syllabus_weight",
        )
        safe_questions = [
            {field: question[field] for field in public_fields if field in question}
            for question in questions
        ]
        return {
            "exam_id": exam_id,
            "questions": safe_questions,
            "limit": limit,
            "offset": offset,
            "total_count": total_count,
            "strategy": strategy,
            "strategy_reason": strategy_reason,
            "focus_topic": focus_topic,
        }
    except HTTPException:
        raise
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Question database request failed.")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Question database is temporarily unreachable.")
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Question database returned an invalid response.") from exc


@app.post("/v1/questions/{question_id}/answer")
async def answer_verified_question(
    question_id: UUID,
    payload: QuestionAnswerIn,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    """Grade on the server and save an attempt; answer keys never come from the client."""
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer access token required.")
    if not idempotency_key:
        raise HTTPException(status_code=400, detail="Idempotency-Key header is required.")
    try:
        idempotency_key = str(UUID(idempotency_key))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Idempotency-Key must be a UUID.") from exc

    if firestore_enabled():
        try:
            user_id = await resolve_app_user_id(None, token, "", "", "")
            question = await get_question(str(question_id))
            if not question:
                raise HTTPException(404, "Verified question not found.")
            answer_key = question.get("answer_key")
            if answer_key not in {"A", "B", "C", "D"}:
                raise HTTPException(502, "Verified question has an invalid answer key.")
            saved, _created = await save_attempt(
                user_id=user_id, question_id=str(question_id), idempotency_key=idempotency_key,
                answer_given=payload.answer_given, is_correct=payload.answer_given == answer_key,
                elapsed_ms=payload.elapsed_ms, confidence=payload.confidence,
            )
            return {"saved": True, "is_correct": saved["is_correct"], "answer_key": answer_key,
                    "solution_steps": question.get("solution_steps") or [],
                    "source_document": question.get("source_document"),
                    "source_page": str(question.get("source_page"))}
        except HTTPException:
            raise
        except PermissionError as exc:
            raise HTTPException(403, "Account access restricted.") from exc
        except ValueError as exc:
            raise HTTPException(409, "Idempotency-Key was already used for a different answer.") from exc
        except Exception as exc:
            raise HTTPException(503, "Attempt save could not be confirmed; retry safely.") from exc

    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not anon_key or not service_key:
        raise HTTPException(status_code=503, detail="Question and attempt services are not configured.")


    admin_headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    try:
        async with pooled_http_client(12.0) as client:
            user_id = await resolve_app_user_id(client, token, base_url, anon_key, service_key)


            question_response = await safe_get(client,
                f"{base_url}/rest/v1/questions",
                params={
                    "select": "id,answer_key,solution_steps,source_document,source_page,active,source_verified",
                    "id": f"eq.{question_id}",
                    "active": "eq.true",
                    "source_verified": "eq.true",
                    "limit": "1",
                },
                headers=admin_headers,
            )
            question_response.raise_for_status()
            matches = _upstream_list(question_response, "Verified question service returned invalid question data.")
            if not matches:
                raise HTTPException(status_code=404, detail="Verified question not found.")
            question = matches[0]
            answer_key = question.get("answer_key")
            solution_steps = question.get("solution_steps")
            source_document = question.get("source_document")
            source_page = question.get("source_page")
            if answer_key not in {"A", "B", "C", "D"}:
                raise HTTPException(status_code=502, detail="Verified question has an invalid answer key.")
            # A verified answer can still be graded when explanatory steps are not
            # available; reject malformed steps, but do not block grading on absence.
            if solution_steps is None:
                solution_steps = []
            if (
                not isinstance(solution_steps, list)
                or any(not isinstance(step, str) or not step.strip() for step in solution_steps)
            ):
                raise HTTPException(status_code=502, detail="Verified question has invalid solution steps.")
            if not isinstance(source_document, str) or not source_document.strip():
                raise HTTPException(status_code=502, detail="Verified question is missing source attribution.")
            if not isinstance(source_page, (str, int)) or not str(source_page).strip():
                raise HTTPException(status_code=502, detail="Verified question is missing source-page attribution.")
            is_correct = payload.answer_given == answer_key

            # Ignore duplicate keys so a client retry cannot create a second attempt.
            attempt_response = await client.post(
                f"{base_url}/rest/v1/attempts",
                params={"on_conflict": "user_id,idempotency_key"},
                headers={
                    **admin_headers,
                    "Content-Type": "application/json",
                    "Prefer": "resolution=ignore-duplicates,return=representation",
                },
                json={
                    "user_id": user_id,
                    "question_id": str(question_id),
                    "idempotency_key": str(idempotency_key),
                    "is_correct": is_correct,
                    "elapsed_ms": payload.elapsed_ms,
                    "confidence": payload.confidence,
                    "answer_given": payload.answer_given,
                },
            )
            if attempt_response.status_code in (401, 403):
                raise HTTPException(status_code=403, detail="Attempt was rejected by database access policies.")
            attempt_response.raise_for_status()
            saved_rows = _upstream_list(attempt_response, "Attempt database returned invalid save data.") if attempt_response.content else []
            if saved_rows:
                saved = saved_rows[0]
                required_saved_fields = {
                    "user_id", "question_id", "idempotency_key", "answer_given",
                    "is_correct", "elapsed_ms", "confidence",
                }
                if (
                    not required_saved_fields.issubset(saved)
                    or not isinstance(saved.get("user_id"), str)
                    or not isinstance(saved.get("question_id"), str)
                    or not isinstance(saved.get("idempotency_key"), str)
                    or saved.get("answer_given") not in {"A", "B", "C", "D"}
                    or type(saved.get("is_correct")) is not bool
                    or type(saved.get("elapsed_ms")) is not int
                    or saved["elapsed_ms"] < 0
                    or (saved.get("confidence") is not None and type(saved.get("confidence")) is not int)
                    or str(saved.get("user_id")) != str(user_id)
                    or str(saved.get("question_id")) != str(question_id)
                    or str(saved.get("idempotency_key")) != str(idempotency_key)
                    or saved.get("answer_given") != payload.answer_given
                    or saved.get("is_correct") is not is_correct
                    or saved.get("elapsed_ms") != payload.elapsed_ms
                    or saved.get("confidence") != payload.confidence
                ):
                    raise HTTPException(status_code=502, detail="Attempt database response did not confirm the submitted answer.")
            if not saved_rows:
                # A concurrent duplicate request may have won the insert; return its saved result.
                existing_response = await safe_get(client,
                    f"{base_url}/rest/v1/attempts",
                    params={
                        "select": "idempotency_key,question_id,is_correct,answer_given,elapsed_ms,confidence",
                        "user_id": f"eq.{user_id}",
                        "idempotency_key": f"eq.{idempotency_key}",
                        "limit": "1",
                    },
                    headers=admin_headers,
                )
                existing_response.raise_for_status()
                saved_rows = _upstream_list(existing_response, "Attempt database returned invalid idempotency data.")
                if not saved_rows:
                    raise HTTPException(status_code=503, detail="Attempt save could not be confirmed; retry safely.")
                existing = saved_rows[0]
                required_existing_fields = {
                    "idempotency_key", "question_id", "is_correct", "answer_given",
                    "elapsed_ms", "confidence",
                }
                # Bind the idempotency key to one exact logical submission.
                if (
                    not required_existing_fields.issubset(existing)
                    or not isinstance(existing.get("idempotency_key"), str)
                    or not isinstance(existing.get("question_id"), str)
                    or type(existing.get("is_correct")) is not bool
                    or existing.get("answer_given") not in {"A", "B", "C", "D"}
                    or type(existing.get("elapsed_ms")) is not int
                    or existing["elapsed_ms"] < 0
                    or (existing.get("confidence") is not None and type(existing.get("confidence")) is not int)
                    or str(existing.get("idempotency_key")) != str(idempotency_key)
                    or str(existing.get("question_id")) != str(question_id)
                    or existing.get("answer_given") != payload.answer_given
                    or existing.get("elapsed_ms") != payload.elapsed_ms
                    or existing.get("confidence") != payload.confidence
                ):
                    raise HTTPException(status_code=409, detail="Idempotency-Key was already used for a different answer.")
                is_correct = bool(existing["is_correct"])
    except HTTPException:
        raise
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Question or attempt database request failed.")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Question or attempt service is temporarily unreachable.")
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Question or attempt service returned an invalid response.") from exc

    return {
        "saved": True,
        "is_correct": is_correct,
        "answer_key": answer_key,
        "solution_steps": solution_steps,
        "source_document": source_document,
        "source_page": str(source_page),
    }


def summarize_attempt_rows(rows: list[dict]) -> dict:
    total = len(rows)
    correct = sum(1 for row in rows if row.get("is_correct") is True)
    last_five = rows[:5]
    last_five_correct = sum(1 for row in last_five if row.get("is_correct") is True)
    average_elapsed_ms = round(sum(int(row.get("elapsed_ms") or 0) for row in rows) / total) if total else None

    topic_stats = {}
    seen_questions = set()
    repeat_rows = []
    for row in rows:
        question_id = row.get("question_id")
        if question_id:
            if question_id in seen_questions:
                repeat_rows.append(row)
            else:
                seen_questions.add(question_id)
        question = row.get("questions") or {}
        topic = question.get("topics") or {}
        topic_slug = topic.get("slug") or str(question.get("topic_id") or "unclassified")
        topic_name = topic.get("name") or ("Unclassified" if topic_slug == "unclassified" else topic_slug)
        stats = topic_stats.setdefault(topic_slug, {"topic": topic_name, "attempts": 0, "correct": 0, "elapsed_ms": 0})
        stats["attempts"] += 1
        stats["correct"] += 1 if row.get("is_correct") is True else 0
        stats["elapsed_ms"] += int(row.get("elapsed_ms") or 0)

    topic_performance = []
    for slug, stats in topic_stats.items():
        topic_performance.append({
            "slug": slug,
            "topic": stats["topic"],
            "attempts": stats["attempts"],
            "accuracy_pct": round(stats["correct"] * 100 / stats["attempts"], 1),
            "average_time_seconds": round(stats["elapsed_ms"] / stats["attempts"] / 1000, 1),
        })
    topic_performance.sort(key=lambda item: (item["accuracy_pct"], -item["attempts"]))
    eligible_weak_topics = [topic for topic in topic_performance if topic["attempts"] >= 3]
    repeat_correct = sum(1 for row in repeat_rows if row.get("is_correct") is True)

    return {
        "total_attempts": total,
        "overall_accuracy_pct": round(correct * 100 / total, 1) if total else None,
        "last_5_accuracy_pct": round(last_five_correct * 100 / len(last_five), 1) if last_five else None,
        "average_time_seconds": round(average_elapsed_ms / 1000, 1) if average_elapsed_ms is not None else None,
        "repeat_accuracy_pct": round(repeat_correct * 100 / len(repeat_rows), 1) if repeat_rows else None,
        "recent_attempts": len(last_five),
        "weakest_topic": eligible_weak_topics[0] if eligible_weak_topics else None,
        "topic_performance": topic_performance,
        "data_window": "latest 1000 attempts",
    }


@app.get("/v1/attempts/history")
async def attempts_history(
    request: Request,
    exam_id: Literal["rrb_ntpc"] = "rrb_ntpc",
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """Return a paginated, user-scoped answer history without exposing answer keys."""
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer access token required.")

    if firestore_enabled():
        try:
            user_id = await resolve_app_user_id(None, token, "", "", "")
            rows = await list_attempts(user_id=user_id, limit=limit, offset=offset)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(503, "Attempt history service is temporarily unavailable.") from exc
        _validate_attempt_rows(rows)
        history = []
        for row in rows:
            question = await get_question(str(row.get("question_id")))
            if not question or question.get("exam_id") != exam_id:
                continue
            history.append({
                "question_id": row.get("question_id"),
                "question_text": question.get("question_text"),
                "topic": question.get("topic_name") or question.get("topic_id") or "Unclassified",
                "is_correct": row.get("is_correct") is True,
                "answer_given": row.get("answer_given"),
                "elapsed_ms": row.get("elapsed_ms"),
                "created_at": row.get("created_at"),
                "source_document": question.get("source_document"),
                "source_page": question.get("source_page"),
            })
        return {"exam_id": exam_id, "attempts": history, "limit": limit, "offset": offset}

    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not anon_key or not service_key:
        raise HTTPException(status_code=503, detail="Attempt history is not configured.")


    admin_headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    try:
        async with pooled_http_client(12.0) as client:
            user_id = await resolve_app_user_id(client, token, base_url, anon_key, service_key)

            response = await safe_get(client,
                f"{base_url}/rest/v1/attempts",
                params={
                    "select": "question_id,answer_given,is_correct,elapsed_ms,created_at,questions!inner(exam_id,topic_id,question_text,source_document,source_page,topics(name,slug))",
                    "user_id": f"eq.{user_id}",
                    "questions.exam_id": f"eq.{exam_id}",
                    "order": "created_at.desc",
                    "limit": str(limit),
                    "offset": str(offset),
                },
                headers=admin_headers,
            )
            response.raise_for_status()
            rows = _upstream_list(response, "Attempt history database returned invalid data.")
            _validate_attempt_rows(rows, require_history_details=True)
    except HTTPException:
        raise
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Attempt history database request failed.")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Attempt history database is temporarily unreachable.")
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Attempt history database returned an invalid response.") from exc

    history = []
    for row in rows:
        question = row.get("questions") or {}
        topic = question.get("topics") or {}
        history.append({
            "question_id": row.get("question_id"),
            "question_text": question.get("question_text"),
            "topic": topic.get("name") or topic.get("slug") or "Unclassified",
            "is_correct": row.get("is_correct") is True,
            "answer_given": row.get("answer_given"),
            "elapsed_ms": row.get("elapsed_ms"),
            "created_at": row.get("created_at"),
            "source_document": question.get("source_document"),
            "source_page": question.get("source_page"),
        })
    return {"exam_id": exam_id, "attempts": history, "limit": limit, "offset": offset}


@app.get("/v1/attempts/summary")
async def attempts_summary(request: Request, exam_id: Literal["rrb_ntpc"] = "rrb_ntpc"):
    """Compute user-only accuracy, speed and topic signals after verifying the Supabase session."""
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Bearer access token required.")
    if firestore_enabled():
        try:
            user_id = await resolve_app_user_id(None, token, "", "", "")
            attempts = await list_attempts(user_id=user_id, limit=1000)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(503, "Attempt summary service is temporarily unavailable.") from exc
        _validate_attempt_rows(attempts)
        rows = []
        for attempt in attempts:
            question = await get_question(str(attempt.get("question_id")))
            if not question or question.get("exam_id") != exam_id:
                continue
            rows.append({
                **attempt,
                "questions": {"topic_id": question.get("topic_id"),
                              "topics": {"name": question.get("topic_name"), "slug": question.get("topic_id")}},
            })
        summary = summarize_attempt_rows(rows)
        summary["exam_id"] = exam_id
        return summary
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    anon_key = os.getenv("SUPABASE_ANON_KEY", "")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base_url or not anon_key or not service_key:
        raise HTTPException(status_code=503, detail="Attempt history is not configured.")


    admin_headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    try:
        async with pooled_http_client(12.0) as client:
            user_id = await resolve_app_user_id(client, token, base_url, anon_key, service_key)

            response = await safe_get(client,
                f"{base_url}/rest/v1/attempts",
                params={
                    "select": "is_correct,elapsed_ms,created_at,question_id,questions!inner(exam_id,topic_id,topics(name,slug))",
                    "user_id": f"eq.{user_id}",
                    "questions.exam_id": f"eq.{exam_id}",
                    "order": "created_at.desc",
                    "limit": "1000",
                },
                headers=admin_headers,
            )
            if response.status_code in (401, 403):
                raise HTTPException(status_code=502, detail="Attempt history access was rejected.")
            if response.status_code >= 500:
                raise HTTPException(status_code=502, detail="Attempt history database is temporarily unavailable.")
            response.raise_for_status()
            rows = _upstream_list(response, "Attempt history database returned invalid data.")
            _validate_attempt_rows(rows)
    except HTTPException:
        raise
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=502, detail="Attempt history request failed.")
    except httpx.HTTPError:
        raise HTTPException(status_code=503, detail="Attempt history service is temporarily unreachable.")
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Attempt history service returned an invalid response.") from exc

    summary = summarize_attempt_rows(rows)
    summary["exam_id"] = exam_id
    return summary
