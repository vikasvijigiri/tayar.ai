"""Opt-in account deletion request API. No permanent erasure here."""
import asyncio
import os
import time
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict
from starlette.responses import JSONResponse

from app import firebase_auth
from app.firestore_backend import is_enabled as firestore_enabled
from app.identity import lookup_app_user_id

router = APIRouter(prefix="/v1/me", tags=["Account lifecycle"])


class DeletionConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: Literal["DELETE MY ACCOUNT"]


class RecoveryConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmation: Literal["REQUEST ACCOUNT RECOVERY"]


def recent_authentication(claims: dict, now: float) -> bool:
    authenticated = claims.get("auth_time")
    return type(authenticated) is int and -30 <= now - authenticated <= 300


@router.post("/deletion-requests", status_code=202)
async def request_deletion(payload: DeletionConfirmation, request: Request,
                           idempotency_key: UUID = Header(alias="Idempotency-Key")):
    return await _request_lifecycle(request, idempotency_key, recovery=False)


@router.post("/recovery-requests", status_code=202)
async def request_recovery(payload: RecoveryConfirmation, request: Request,
                           idempotency_key: UUID = Header(alias="Idempotency-Key")):
    return await _request_lifecycle(request, idempotency_key, recovery=True)


async def _request_lifecycle(request: Request, idempotency_key: UUID, *, recovery: bool):
    flag = "ACCOUNT_RECOVERY_REQUESTS_ENABLED" if recovery else "ACCOUNT_DELETION_REQUESTS_ENABLED"
    action = "recovery" if recovery else "deletion"
    expected = "review" if recovery else "pending"
    if os.getenv(flag, "false") != "true":
        raise HTTPException(404, "Not found.")
    if os.getenv("ACCOUNT_ACCESS_ENFORCED", "false") != "true" or os.getenv("FIREBASE_AUTH_ENABLED", "false") != "true":
        raise HTTPException(503, f"Account {action} is unavailable.")
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(401, "Bearer access token required.", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = await asyncio.to_thread(firebase_auth.verify_firebase_id_token, token.strip(), check_revoked=True)
    except firebase_auth.FirebaseTokenError as exc:
        raise HTTPException(401, "Invalid or expired access token.") from exc
    except firebase_auth.FirebaseAuthConfigurationError as exc:
        raise HTTPException(503, f"Account {action} is unavailable.") from exc
    if not recent_authentication(claims, time.time()):
        raise HTTPException(403, "Recent sign-in required.")
    if firestore_enabled():
        try:
            from app.firestore_backend import create_lifecycle_request
            learner = await create_lifecycle_request(
                user_id=claims["uid"], request_id=str(idempotency_key), action=action
            )
        except PermissionError as exc:
            raise HTTPException(403, "Account access restricted.") from exc
        except ValueError as exc:
            raise HTTPException(409, "Request key conflict.") from exc
        except Exception as exc:
            raise HTTPException(503, f"Account {action} is unavailable.") from exc
        if not isinstance(learner, dict) or learner.get("request_id") != str(idempotency_key) or learner.get("status") != expected:
            raise HTTPException(502, f"Invalid {action} receipt.")
        return JSONResponse({"request_id": str(idempotency_key), "status": expected}, status_code=202,
                            headers={"Cache-Control": "no-store"})
    base = os.getenv("SUPABASE_URL", "").rstrip("/")
    service = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    if not base or not service:
        raise HTTPException(503, f"Account {action} is unavailable.")
    from app.main import pooled_http_client

    try:
        async with pooled_http_client(12.0) as client:
            learner = await lookup_app_user_id(client, base, service, "firebase", claims["uid"])
            result = await client.post(
                f"{base}/rest/v1/rpc/request_account_{action}",
                headers={"apikey": service, "Authorization": f"Bearer {service}"},
                json={"p_user": learner, "p_request": str(idempotency_key)},
            )
            if result.status_code >= 400:
                try:
                    error = result.json()
                except ValueError:
                    error = None
                code = error.get("code") if isinstance(error, dict) else None
                if code == "23505":
                    raise HTTPException(409, "Request key conflict.")
                if code == "PT403":
                    raise HTTPException(403, "Account access restricted.")
                raise HTTPException(503, f"Account {action} is unavailable.")
    except httpx.HTTPError as exc:
        raise HTTPException(503, f"Account {action} is unavailable.") from exc
    try:
        body = result.json()
        if not isinstance(body, dict) or set(body) != {"request_id", "status"} or body["status"] != expected:
            raise ValueError("Invalid receipt")
        receipt = str(UUID(body["request_id"]))
        if receipt != str(idempotency_key):
            raise ValueError("Receipt does not match request")
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(502, f"Invalid {action} receipt.") from exc
    return JSONResponse({"request_id": receipt, "status": expected}, status_code=202,
                        headers={"Cache-Control": "no-store"})
