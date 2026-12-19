"""Firebase ID-token verification foundation.

This module is intentionally additive: current Supabase bearer-token routes remain
unchanged until the mobile Firebase sign-in and account-linking rollout is ready.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Any

import firebase_admin
from firebase_admin import auth, credentials
from firebase_admin.exceptions import FirebaseError


class FirebaseAuthConfigurationError(RuntimeError):
    """Firebase Admin credentials or project configuration are unavailable."""


class FirebaseTokenError(ValueError):
    """A Firebase ID token is invalid, expired, revoked, or disabled."""


def validate_staging_credentials(project_id: str) -> None:
    """Fail closed before any staging SDK initialization or Firestore access."""
    if os.getenv("APP_ENVIRONMENT") != "staging":
        return
    expected = os.getenv("FIREBASE_STAGING_PROJECT_ID", "").strip()
    production = os.getenv("FIREBASE_PRODUCTION_PROJECT_ID", "").strip()
    if not expected or not production or project_id != expected or expected == production:
        raise FirebaseAuthConfigurationError("Staging requires a distinct, explicitly approved Firebase project.")
    if any(os.getenv(key) for key in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST", "GOOGLE_APPLICATION_CREDENTIALS")):
        raise FirebaseAuthConfigurationError("Cloud staging forbids emulator and alternate credential configuration.")
    try:
        info = json.loads(os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", ""))
    except (ValueError, TypeError):
        raise FirebaseAuthConfigurationError("Staging requires explicit QA service account credentials.") from None
    if not isinstance(info, dict) or info.get("project_id") != expected or info.get("type") != "service_account":
        raise FirebaseAuthConfigurationError("Staging service account must belong to the approved QA project.")


@lru_cache(maxsize=1)
def get_firebase_app():
    """Create one Admin SDK app per API process; credentials never come from clients."""
    project_id = os.getenv("FIREBASE_PROJECT_ID", "").strip()
    if not project_id:
        raise FirebaseAuthConfigurationError("FIREBASE_PROJECT_ID is not configured.")
    validate_staging_credentials(project_id)

    try:
        try:
            app = firebase_admin.get_app()
            if os.getenv("APP_ENVIRONMENT") == "staging" and app.project_id != project_id:
                raise FirebaseAuthConfigurationError("Existing Firebase application does not match the QA project.")
            return app
        except ValueError:
            service_account_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
            credential = None
            if service_account_json:
                try:
                    service_account_info = json.loads(service_account_json)
                except json.JSONDecodeError as exc:
                    raise FirebaseAuthConfigurationError(
                        "FIREBASE_SERVICE_ACCOUNT_JSON must contain valid JSON."
                    ) from exc
                if not isinstance(service_account_info, dict):
                    raise FirebaseAuthConfigurationError(
                        "FIREBASE_SERVICE_ACCOUNT_JSON must contain a JSON object."
                    )
                credential = credentials.Certificate(service_account_info)

            # When no JSON secret is supplied, Admin SDK uses Application Default
            # Credentials (for example GOOGLE_APPLICATION_CREDENTIALS on Render).
            return firebase_admin.initialize_app(
                credential=credential,
                options={"projectId": project_id},
            )
    except FirebaseAuthConfigurationError:
        raise
    except Exception as exc:
        raise FirebaseAuthConfigurationError(
            "Firebase Admin SDK could not initialize. Check server credentials and project ID."
        ) from exc


def verify_firebase_id_token(id_token: str, *, check_revoked: bool = True) -> dict[str, Any]:
    """Verify signature, issuer/project, expiry and (by default) revocation.

    Returns the decoded claims only after Admin SDK verification. Callers must use
    the verified uid; never accept a UID or role from request JSON or user claims.
    """
    if not isinstance(id_token, str) or not id_token.strip():
        raise FirebaseTokenError("A Firebase ID token is required.")

    app = get_firebase_app()
    try:
        claims = auth.verify_id_token(
            id_token.strip(),
            app=app,
            check_revoked=check_revoked,
        )
    except (ValueError, auth.InvalidIdTokenError, auth.ExpiredIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError) as exc:
        raise FirebaseTokenError("Invalid or expired Firebase ID token.") from exc

    except FirebaseError as exc:
        raise FirebaseAuthConfigurationError("Firebase authentication is temporarily unavailable.") from exc

    uid = claims.get("uid") if isinstance(claims, dict) else None
    if not isinstance(uid, str) or not uid.strip():
        raise FirebaseTokenError("Verified Firebase token did not contain a valid UID.")
    return claims
