"""One bounded worker iteration; never run automatically or erase data.

Only Firebase-only identities are supported. Unsupported legacy identities
fail closed for review; no claim of complete account deletion is made.
"""
from firebase_admin import auth

from app.firebase_auth import get_firebase_app


def revoke_identities(identities: list[dict]) -> bool:
    if not isinstance(identities, list) or not identities:
        return False
    if any(not isinstance(item, dict) or item.get("provider") != "firebase"
           or not isinstance(item.get("subject"), str) or not item["subject"].strip()
           for item in identities):
        return False
    try:
        app = get_firebase_app()
        for item in identities:
            auth.revoke_refresh_tokens(item["subject"], app=app)
    except Exception:
        # Do not persist raw provider exceptions or identifiers in logs.
        return False
    return True
