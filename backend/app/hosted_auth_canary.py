"""Opt-in deploy-time synthetic Firebase canary; no public token issuer.

Runs only on the specifically approved Render production service. Creates at
most one clearly labelled, non-personal account; never modifies real users.
Provider tokens are held in memory and never returned, stored or logged.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from firebase_admin import auth

from app.firebase_auth import get_firebase_app
from scripts.production_auth_smoke import NoRedirect, verify

PROJECT = "tayar-ai-9"
SERVICE = "srv-dbe4uo7avr4c73a40gk0"
UID = "tayar-synthetic-hosted-canary-9c62d7b94cab41f4"
LABEL = "Tayar automated synthetic auth canary"
KEY_PATTERN = re.compile(r"AIza[A-Za-z0-9_-]{35}")
REVISION = re.compile(r"[a-f0-9]{40}")
logger = logging.getLogger("tayar.auth_canary")


def configured_key(env):
    if env.get("HOSTED_AUTH_CANARY_ENABLED") != "true":
        return None
    key = env.get("HOSTED_AUTH_CANARY_CLIENT_KEY", "")
    if (env.get("RENDER_SERVICE_ID") != SERVICE or not REVISION.fullmatch(env.get("RENDER_GIT_COMMIT", ""))
            or env.get("RENDER_GIT_BRANCH") != "main" or env.get("RENDER_GIT_REPO_SLUG") != "vikasvijigiri/tayar.ai"
            or env.get("IS_PULL_REQUEST") == "true"
            or env.get("FIREBASE_PROJECT_ID") != PROJECT or env.get("DATA_BACKEND") != "firestore"
            or env.get("APP_ENVIRONMENT") in ("staging", "test")
            or env.get("FIREBASE_AUTH_EMULATOR_HOST") or env.get("FIRESTORE_EMULATOR_HOST")
            or not KEY_PATTERN.fullmatch(key)):
        raise RuntimeError("Hosted auth canary configuration rejected")
    return key


def synthetic_user(app):
    try:
        user = auth.get_user(UID, app=app)
    except auth.UserNotFoundError:
        try:
            user = auth.create_user(uid=UID, display_name=LABEL, app=app)
        except auth.UidAlreadyExistsError:
            user = auth.get_user(UID, app=app)
    if (user.uid != UID or user.display_name != LABEL or user.email or user.phone_number
            or user.disabled or user.provider_data or user.custom_claims):
        raise RuntimeError("Synthetic identity collision")
    return user


def provider_post(*, key, refresh_token=None, custom_token=None):
    """Fixed Firebase REST endpoints only. Never follow redirects or log errors."""
    if refresh_token is None and custom_token is not None:
        origin = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithCustomToken"
        body = json.dumps({"token": custom_token, "returnSecureToken": True}).encode()
        content_type = "application/json"
    elif custom_token is None and refresh_token is not None:
        origin = "https://securetoken.googleapis.com/v1/token"
        body = urlencode({"grant_type": "refresh_token", "refresh_token": refresh_token}).encode()
        content_type = "application/x-www-form-urlencoded"
    else:
        raise RuntimeError("Canary exchange requires exactly one credential")
    request = Request(origin + "?" + urlencode({"key": key}), data=body,
                      headers={"Content-Type": content_type, "Accept": "application/json"}, method="POST")
    try:
        with build_opener(NoRedirect()).open(request, timeout=15) as response:
            raw = response.read(65537)
            if response.status != 200 or len(raw) > 65536:
                raise RuntimeError("Unexpected provider response")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise RuntimeError("Unexpected provider response")
            return payload
    except Exception:
        raise RuntimeError("Firebase canary exchange rejected") from None


def run_canary(key, *, app_factory=get_firebase_app, post=provider_post, check=verify):
    app = app_factory()
    if app.project_id != PROJECT:
        raise RuntimeError("Unexpected Firebase project")
    synthetic_user(app)
    custom = auth.create_custom_token(UID, app=app).decode("ascii")
    result = post(key=key, custom_token=custom)
    initial, refresh = result.get("idToken"), result.get("refreshToken")
    if not isinstance(initial, str) or not isinstance(refresh, str) or not initial or not refresh:
        raise RuntimeError("Firebase credentials missing")
    # Hosted API verifies token signature, revocation, expected UID and no learner history.
    check(initial, UID)
    renewed = post(key=key, refresh_token=refresh)
    if renewed.get("user_id") != UID or not isinstance(renewed.get("id_token"), str):
        raise RuntimeError("Firebase refresh identity mismatch")
    check(renewed["id_token"], UID)


async def run_configured_canary():
    """Background check only: never make application startup depend on it."""
    try:
        key = configured_key(os.environ)
        if key is None:
            return
        # Render must finish routing traffic before the public HTTPS checks.
        await asyncio.sleep(30)
        await asyncio.to_thread(run_canary, key)
    except Exception:
        logger.warning("HOSTED_AUTH_CANARY_FAILED")
        return
    logger.warning("HOSTED_AUTH_CANARY_PASSED revision=%s", os.environ["RENDER_GIT_COMMIT"])
