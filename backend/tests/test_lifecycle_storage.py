import pytest

from app.identity_tombstone import fingerprint
from app.ledger_storage import load, persist
from app.restore_ledger import backup_digest, seal

KEY = b"x" * 32
DIGEST = backup_digest(b"backup")


def test_snapshot_survives_new_reader_and_rejects_overwrite(tmp_path):
    blob = seal([], KEY, 1, DIGEST)
    path = persist(tmp_path, blob, KEY, 1, DIGEST)
    assert persist(tmp_path, blob, KEY, 1, DIGEST) == path
    assert load(tmp_path, KEY, 1, DIGEST) == []
    entries = [{"request_id": "11111111-1111-4111-8111-111111111111",
                "user_id": "22222222-2222-4222-8222-222222222222", "state": "pending"}]
    with pytest.raises(ValueError, match="conflict"):
        persist(tmp_path, seal(entries, KEY, 1, DIGEST), KEY, 1, DIGEST)
    with pytest.raises(FileNotFoundError):
        load(tmp_path, KEY, 2, DIGEST)
    path.write_bytes(b"tampered")
    with pytest.raises(ValueError):
        load(tmp_path, KEY, 1, DIGEST)


def test_tombstone_domain_and_key_separation():
    value = fingerprint("firebase", "fixture", KEY)
    assert len(value) == 64
    assert value == fingerprint("firebase", "fixture", KEY)
    assert value != fingerprint("supabase", "fixture", KEY)
    assert value != fingerprint("firebase", "fixture", b"y"*32)
    with pytest.raises(ValueError):
        fingerprint("firebase", "fixture", b"short")
