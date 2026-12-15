"""One bounded worker iteration; never run automatically or erase data.

Only Firebase-only identities are supported. Unsupported legacy identities
fail closed for review; no claim of complete account deletion is made.
"""
import os
from uuid import UUID, uuid4

import httpx
from firebase_admin import auth

from app.firebase_auth import get_firebase_app
from app.firestore_backend import is_enabled as firestore_enabled
from app.provider_erasure import erase_provider_accounts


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


def run_once(client: httpx.Client, base_url: str, service_key: str) -> str:
    """Process one job using a fresh lease; caller owns environment authorization."""
    if firestore_enabled():
        try:
            from app.firestore_backend import get_firestore_client
            db = get_firestore_client()
            jobs = list(db.collection_group("deletion_requests").where("status", "==", "pending").limit(1).stream())
            if not jobs:
                return "idle"
            job = jobs[0]
            user_ref = job.reference.parent.parent
            if user_ref is None or not user_ref.id:
                return "invalid_job"
            auth.revoke_refresh_tokens(user_ref.id, app=get_firebase_app())
            job.reference.update({"status": "revoked"})
            return "revoked"
        except Exception:
            return "unavailable"
    lease = str(uuid4())
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    root = base_url.rstrip("/") + "/rest/v1/rpc/"
    try:
        response = client.post(root + "claim_account_revocation", headers=headers,
                               json={"p_lease": lease})
        response.raise_for_status()
        job = response.json()
        if job is None:
            return "idle"
        if not isinstance(job, dict) or set(job) != {"request_id", "lease_id", "identities"}:
            return "invalid_job"
        request_id = str(UUID(job["request_id"]))
        if job["lease_id"] != lease:
            return "invalid_job"
        success = revoke_identities(job["identities"])
        # Provider deletion is a distinct, opt-in phase. It is only reachable
        # in the isolated Firebase emulator mode enforced by the adapter; a
        # failed/unsupported deletion remains pending for review and can never
        # be reported as complete.
        if success and os.getenv("ISOLATED_PROVIDER_ERASURE_ENABLED") == "true":
            success = erase_provider_accounts(job["identities"], client, base_url, service_key)
        response = client.post(root + "finish_account_revocation", headers=headers,
                               json={"p_request": request_id, "p_lease": lease, "p_success": success})
        response.raise_for_status()
        state = response.json()
        if state not in (("revoked",) if success else ("pending", "review")):
            return "invalid_result"
        return state
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        # The durable lease expires if completion cannot be acknowledged.
        return "unavailable"
