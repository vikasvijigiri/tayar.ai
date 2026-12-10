"""Provider-independent resolution of authenticated Tayar.ai learner identities."""
from __future__ import annotations

import asyncio
import os
from uuid import UUID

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


async def resolve_app_user_id(
    client, token: str, base_url: str, anon_key: str, service_key: str
) -> str:
    """Resolve a Firebase or legacy Supabase bearer token to a stable learner UUID."""
    firebase_enabled = os.getenv("FIREBASE_AUTH_ENABLED", "false").strip().lower()
    if firebase_enabled in {"1", "true", "yes"}:
        try:
            claims = await asyncio.to_thread(
                verify_firebase_id_token, token, check_revoked=True
            )
        except FirebaseAuthConfigurationError as exc:
            raise HTTPException(
                status_code=503, detail="Firebase authentication is not configured."
            ) from exc
        except FirebaseTokenError:
            claims = None

        if claims is not None:
            response = await safe_get(
                client,
                f"{base_url}/rest/v1/user_identities",
                params={
                    "select": "app_user_id",
                    "provider": "eq.firebase",
                    "provider_subject": f"eq.{claims['uid']}",
                    "limit": "1",
                },
                headers=_admin_headers(service_key),
            )
            if response.status_code in (401, 403):
                raise HTTPException(
                    status_code=503,
                    detail="Firebase identity lookup permissions are not configured.",
                )
            response.raise_for_status()
            try:
                rows = response.json()
            except ValueError as exc:
                raise HTTPException(
                    status_code=502,
                    detail="Firebase identity lookup returned invalid data.",
                ) from exc

            if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
                raise HTTPException(
                    status_code=403,
                    detail="Firebase account is not linked to a learner profile.",
                )
            try:
                return str(UUID(str(rows[0].get("app_user_id"))))
            except (ValueError, TypeError, AttributeError) as exc:
                raise HTTPException(
                    status_code=502, detail="Firebase identity mapping is invalid."
                ) from exc

    # Resolve the validated provider subject through the stable app identity map.
    # The migration backfills legacy Supabase UUIDs to the same app_user_id, so
    # existing accounts and attempt history retain their original learner ID.
    subject = await verify_legacy_supabase_user(client, token, base_url, anon_key)
    response = await safe_get(
        client,
        f"{base_url}/rest/v1/user_identities",
        params={
            "select": "app_user_id",
            "provider": "eq.supabase",
            "provider_subject": f"eq.{subject}",
            "limit": "1",
        },
        headers=_admin_headers(service_key),
    )
    if response.status_code in (401, 403):
        raise HTTPException(
            status_code=503,
            detail="Supabase identity lookup permissions are not configured.",
        )
    response.raise_for_status()
    try:
        rows = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Supabase identity lookup returned invalid data.",
        ) from exc
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        raise HTTPException(
            status_code=403,
            detail="Supabase account is not linked to a learner profile.",
        )
    try:
        return str(UUID(str(rows[0].get("app_user_id"))))
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(
            status_code=502, detail="Supabase identity mapping is invalid."
        ) from exc
