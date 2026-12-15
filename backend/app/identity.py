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
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
    except (ValueError, UnicodeError, binascii.Error):
        return None
    issuer = payload.get("iss") if isinstance(payload, dict) else None
    return issuer if isinstance(issuer, str) else None


async def resolve_app_user_id(
    client, token: str, base_url: str, anon_key: str, service_key: str
) -> str:
    """Resolve a Firebase or legacy Supabase bearer token to a stable learner UUID."""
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
            return await lookup_app_user_id(client, base_url, service_key, "firebase", claims["uid"])

    # The foundation migration preserves legacy Supabase UUIDs as app_users.id.
    return await verify_legacy_supabase_user(client, token, base_url, anon_key)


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
