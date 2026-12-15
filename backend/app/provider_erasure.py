"""Explicitly isolated provider deletion adapter. No scheduler or API route."""
import os
from uuid import UUID

import httpx
from firebase_admin import auth

from app.firebase_auth import get_firebase_app


def erase_provider_accounts(identities, client: httpx.Client, base: str, service_key: str) -> bool:
    """Caller must verify durable revocation, retention approval and ownership."""
    if os.getenv("ISOLATED_PROVIDER_ERASURE_ENABLED") != "true":
        return False
    if not os.getenv("FIREBASE_AUTH_EMULATOR_HOST"):
        return False
    # Legacy deletion is not equivalent to session revocation. Never call a
    # hosted legacy admin endpoint here; only support the Firebase emulator.
    if not isinstance(identities, list) or not identities:
        return False
    if any(not isinstance(i, dict) or i.get("provider") != "firebase"
           or not isinstance(i.get("subject"), str) or not i["subject"].strip()
           for i in identities):
        return False
    try:
        app = get_firebase_app()
        for item in identities:
            try:
                auth.delete_user(item["subject"], app=app)
            except auth.UserNotFoundError:
                pass
        return True
    except Exception:
        return False


def validate_legacy_subject(subject: str) -> str:
    """Require a canonical legacy UID; no inferred phone/email ownership."""
    if not isinstance(subject, str) or str(UUID(subject)) != subject:
        raise ValueError("Invalid legacy identity")
    return subject
