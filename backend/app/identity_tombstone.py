"""Keyed provider-subject fingerprints; never use an unkeyed hash of contact data."""
import base64
import hmac
import os


def configured_key() -> tuple[str, bytes] | None:
    """Read an out-of-repository tombstone key; missing config fails open to
    the legacy onboarding path until the guarded SQL contract is deployed."""
    raw = os.getenv("IDENTITY_TOMBSTONE_KEY", "")
    if not raw:
        return None
    try:
        key = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    except (ValueError, TypeError):
        raise ValueError("Invalid tombstone key")
    if len(key) < 32:
        raise ValueError("Invalid tombstone key")
    return os.getenv("IDENTITY_TOMBSTONE_KEY_VERSION", "v1"), key


def fingerprint(provider: str, subject: str, key: bytes) -> str:
    if provider not in ("firebase", "supabase") or not isinstance(subject, str) or not subject.strip():
        raise ValueError("Invalid identity")
    if len(key) < 32:
        raise ValueError("Invalid tombstone key")
    return hmac.digest(key, b"tayar-identity-v1\x00" + provider.encode() + b"\x00" + subject.encode(), "sha256").hex()


def configured_fingerprint(provider: str, subject: str) -> tuple[str, str] | None:
    configured = configured_key()
    if configured is None:
        return None
    version, key = configured
    return version, fingerprint(provider, subject, key)
