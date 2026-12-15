"""Authenticated snapshot format, independent of database backup bytes."""
import hashlib
import hmac
import json
from uuid import UUID


def seal(entries: list[dict], key: bytes, generation: int, backup_sha256: str) -> bytes:
    if len(key) < 32:
        raise ValueError("Invalid signing key")
    payload = json.dumps({"version": 1, "generation": generation,
                          "backup_sha256": backup_sha256, "entries": entries},
                         sort_keys=True, separators=(",", ":")).encode()
    return hmac.digest(key, payload, "sha256").hex().encode() + b"." + payload


def verify(blob: bytes, key: bytes, generation: int, backup_sha256: str) -> list[dict]:
    if len(key) < 32 or len(blob) > 10_000_000:
        raise ValueError("Invalid ledger")
    signature, sep, payload = blob.partition(b".")
    expected = hmac.digest(key, payload, "sha256").hex().encode()
    if not sep or not hmac.compare_digest(signature, expected):
        raise ValueError("Invalid ledger signature")
    body = json.loads(payload)
    if not isinstance(body, dict) or set(body) != {"version", "generation", "backup_sha256", "entries"}:
        raise ValueError("Invalid ledger schema")
    if type(generation) is not int or generation < 1 or type(body["generation"]) is not int:
        raise ValueError("Invalid ledger generation")
    if body["version"] != 1 or body["generation"] != generation or body["backup_sha256"] != backup_sha256:
        raise ValueError("Ledger does not match trusted checkpoint")
    if len(backup_sha256) != 64 or not isinstance(body["entries"], list):
        raise ValueError("Invalid ledger entries")
    seen_users = set()
    seen_requests = set()
    for entry in body["entries"]:
        if not isinstance(entry, dict) or set(entry) != {"request_id", "user_id", "state"}:
            raise ValueError("Invalid entry")
        if entry["state"] not in ("pending", "erased"):
            raise ValueError("Invalid state")
        for field in ("request_id", "user_id"):
            if not isinstance(entry[field], str) or str(UUID(entry[field])) != entry[field]:
                raise ValueError("Invalid identifier")
        if entry["request_id"] in seen_requests or entry["user_id"] in seen_users:
            raise ValueError("Duplicate ledger entry")
        seen_requests.add(entry["request_id"])
        seen_users.add(entry["user_id"])
    return body["entries"]


def backup_digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
