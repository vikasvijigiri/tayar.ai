import pytest

from app.restore_ledger import backup_digest, seal, verify

KEY = b"k" * 32
DIGEST = backup_digest(b"synthetic backup")
ENTRY = {"request_id": "11111111-1111-4111-8111-111111111111",
         "user_id": "22222222-2222-4222-8222-222222222222", "state": "erased"}


def test_valid_ledger():
    entries = [ENTRY]
    assert verify(seal(entries, KEY, 2, DIGEST), KEY, 2, DIGEST) == entries


@pytest.mark.parametrize("case", ["tamper", "wrong_key", "old_generation", "wrong_backup",
                                 "duplicate", "invalid_state", "invalid_id", "extra_field", "empty"])
def test_reject_invalid_ledger(case):
    entries = [ENTRY.copy()]
    if case == "duplicate":
        entries.append(ENTRY.copy())
    if case == "invalid_state":
        entries[0]["state"] = "active"
    if case == "invalid_id":
        entries[0]["user_id"] = "invalid"
    if case == "extra_field":
        entries[0]["subject"] = "unexpected"
    blob = seal(entries, KEY, 2, DIGEST)
    if case == "tamper":
        blob = blob.replace(b"erased", b"pending")
    if case == "empty":
        blob = b""
    with pytest.raises(ValueError):
        verify(blob, b"z"*32 if case == "wrong_key" else KEY,
               3 if case == "old_generation" else 2,
               backup_digest(b"other") if case == "wrong_backup" else DIGEST)
