"""Keyed provider-subject fingerprints; never use an unkeyed hash of contact data."""
import hmac


def fingerprint(provider: str, subject: str, key: bytes) -> str:
    if provider not in ("firebase", "supabase") or not isinstance(subject, str) or not subject.strip():
        raise ValueError("Invalid identity")
    if len(key) < 32:
        raise ValueError("Invalid tombstone key")
    return hmac.digest(key, b"tayar-identity-v1\x00" + provider.encode() + b"\x00" + subject.encode(), "sha256").hex()
