"""Fail-closed restore admission checks for lifecycle erasure ledgers.

This module deliberately has no database or provider side effects.  Restore
orchestration must call it before making a restored database available.  A
missing, mismatched, tampered, or incomplete ledger is a hard failure.
"""

from pathlib import Path

from app.ledger_storage import load
from app.restore_ledger import backup_digest


class RestoreGateError(RuntimeError):
    """The restored database cannot be admitted for traffic."""


def load_for_restore(
    directory: Path,
    key: bytes,
    generation: int,
    backup: bytes,
    *,
    required_user_ids: set[str] | None = None,
) -> list[dict]:
    """Load and validate the immutable ledger for *backup*.

    ``required_user_ids`` is supplied by the restore coordinator from the
    deletion/revocation inventory captured in the same transaction as the
    backup.  Requiring those identities to be present prevents a restore from
    silently admitting a backup with an incomplete erasure checkpoint.
    """
    try:
        entries = load(directory, key, generation, backup_digest(backup))
    except (FileNotFoundError, OSError, TypeError, ValueError) as exc:
        raise RestoreGateError("restore ledger unavailable or invalid") from exc

    required = required_user_ids or set()
    actual = {entry["user_id"] for entry in entries}
    if not required.issubset(actual):
        raise RestoreGateError("restore ledger does not cover lifecycle inventory")
    return entries
