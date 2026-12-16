import pytest

from app.restore_gate import RestoreGateError, load_for_restore
from app.restore_ledger import backup_digest, seal
from app.ledger_storage import persist


KEY = b"x" * 32
USER = "22222222-2222-4222-8222-222222222222"
REQUEST = "11111111-1111-4111-8111-111111111111"


def test_restore_gate_requires_inventory_coverage(tmp_path):
    backup = b"backup"
    digest = backup_digest(backup)
    blob = seal([{"request_id": REQUEST, "user_id": USER, "state": "erased"}], KEY, 1, digest)
    persist(tmp_path, blob, KEY, 1, digest)
    assert load_for_restore(tmp_path, KEY, 1, backup, required_user_ids={USER})[0]["user_id"] == USER

    with pytest.raises(RestoreGateError, match="does not cover"):
        load_for_restore(
            tmp_path,
            KEY,
            1,
            backup,
            required_user_ids={"33333333-3333-4333-8333-333333333333"},
        )


def test_restore_gate_fails_closed_when_checkpoint_missing(tmp_path):
    with pytest.raises(RestoreGateError, match="unavailable or invalid"):
        load_for_restore(tmp_path, KEY, 1, b"backup", required_user_ids={USER})
