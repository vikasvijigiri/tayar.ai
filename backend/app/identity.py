"""Provider-independent resolution of authenticated Tayar.ai learner identities."""
from __future__ import annotations

import asyncio
import base64
import binascii
import json
import os
from uuid import UUID

import httpx
from fastapi import HTTPException

from app.firebase_auth import (
    FirebaseAuthConfigurationError,
    FirebaseTokenError,
    verify_firebase_id_token,
)
from app.firestore_backend import FirestoreConfigurationError, ensure_user
from app.firestore_backend import is_enabled as firestore_enabled
from app.resilience import safe_get


def _admin_headers(service_key: str) -> dict[str, str]:
    return {"apikey": service_key, "Authorization": f"Bearer {service_key}"}


async def verify_legacy_supabase_user(
    client, token: str, base_url: str, anon_key: str
) -> str:
    """Return the legacy subject only after Supabase Auth validates its bearer token."""
    response = await safe_get(
        client,
        f"{base_url}/auth/v1/user",
        headers={"apikey": anon_key, "Authorization": f"Bearer {token}"},
    )
    if response.status_code in (401, 403):
        raise HTTPException(status_code=401, detail="Invalid or expired access token.")
    response.raise_for_status()
    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Authentication provider returned invalid user data.",
        ) from exc

    subject = payload.get("id") if isinstance(payload, dict) else None
    if not isinstance(subject, str) or not subject.strip():
        raise HTTPException(
            status_code=401,
            detail="Authentication provider did not return a valid user.",
        )
    # Supabase Auth validates and owns this subject. Production subjects are UUIDs;
    # preserve the trusted provider value without imposing a second parsing layer.
    return subject


def token_issuer_hint(token: str) -> str | None:
    """Decode only a bounded routing hint; never authenticate from unverified claims."""
    if len(token) > 16384:
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    try:
        payload = json.loads(base64.b64decode(parts[1] + "=" * (-len(parts[1]) % 4), altchars=b"-_", validate=True))
    except (ValueError, UnicodeError, binascii.Error, RecursionError):
        return None
    issuer = payload.get("iss") if isinstance(payload, dict) else None
    return issuer if isinstance(issuer, str) else None


async def resolve_app_user_id(
    client, token: str, base_url: str, anon_key: str, service_key: str
) -> str:
    """Resolve a Firebase or legacy Supabase bearer token to a stable learner UUID."""
    if firestore_enabled():
        try:
            claims = await asyncio.to_thread(verify_firebase_id_token, token, check_revoked=True)
            uid = claims.get("uid") if isinstance(claims, dict) else None
            if not isinstance(uid, str) or not uid.strip():
                raise FirebaseTokenError("Invalid verified subject")
            learner = await ensure_user(uid)
            if not isinstance(learner, dict) or learner.get("id") != uid:
                raise HTTPException(502, "Firebase learner identity is invalid.")
        except FirebaseAuthConfigurationError as exc:
            raise HTTPException(503, "Firebase authentication is not configured.") from exc
        except FirebaseTokenError as exc:
            raise HTTPException(401, "Invalid or expired access token.") from exc
        except PermissionError as exc:
            raise HTTPException(403, "Account access restricted.") from exc
        except FirestoreConfigurationError as exc:
            raise HTTPException(503, "Learner identity service is temporarily unavailable.") from exc
        return uid
    firebase_enabled = os.getenv("FIREBASE_AUTH_ENABLED", "false").strip().lower()
    issuer = token_issuer_hint(token)
    legacy_issuer = base_url.rstrip("/") + "/auth/v1"
    firebase_issuer = bool(issuer and issuer.startswith("https://securetoken.google.com/"))
    # The issuer is a routing hint only; the selected provider still verifies the token.
    if firebase_issuer and firebase_enabled not in {"1", "true", "yes"}:
        raise HTTPException(401, "Invalid or expired access token.")
    if firebase_enabled in {"1", "true", "yes"} and issuer != legacy_issuer:
        try:
            claims = await asyncio.to_thread(
                verify_firebase_id_token, token, check_revoked=True
            )
        except FirebaseAuthConfigurationError as exc:
            raise HTTPException(
                status_code=503, detail="Firebase authentication is not configured."
            ) from exc
        except FirebaseTokenError as exc:
            if firebase_issuer:
                raise HTTPException(401, "Invalid or expired access token.") from exc
            claims = None

        if claims is not None:
            learner = await lookup_app_user_id(client, base_url, service_key, "firebase", claims["uid"])
            await require_active_learner(client, base_url, service_key, learner)
            return learner

    # The foundation migration preserves legacy Supabase UUIDs as app_users.id.
    learner = await verify_legacy_supabase_user(client, token, base_url, anon_key)
    await require_active_learner(client, base_url, service_key, learner)
    return learner


async def lookup_app_user_id(client, base_url: str, service_key: str, provider: str, subject: str) -> str:
    try:
        response = await safe_get(
            client, f"{base_url}/rest/v1/user_identities",
            params={"select": "app_user_id", "provider": f"eq.{provider}",
                    "provider_subject": f"eq.{subject}", "limit": "2"},
            headers=_admin_headers(service_key),
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc
    try:
        rows = response.json()
        if rows == []:
            raise HTTPException(403, "Firebase account is not linked to a learner profile.")
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise ValueError("Invalid mapping")
        return str(UUID(rows[0]["app_user_id"]))
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise HTTPException(502, "Firebase identity mapping is invalid.") from exc


async def require_active_learner(client, base_url: str, service_key: str, learner: str) -> None:
    """Rollout flag: enable only after lifecycle migration and compatibility rehearsal."""
    if os.getenv("ACCOUNT_ACCESS_ENFORCED", "false").lower() != "true":
        return
    try:
        response = await safe_get(
            client, f"{base_url}/rest/v1/app_users",
            params={"select": "access_state", "id": f"eq.{learner}", "limit": "2"},
            headers=_admin_headers(service_key),
        )
        response.raise_for_status()
        rows = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, "Account access verification unavailable.") from exc
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise HTTPException(503, "Account access verification unavailable.")
    if rows[0].get("access_state") != "active":
        raise HTTPException(403, "Account access restricted.")
