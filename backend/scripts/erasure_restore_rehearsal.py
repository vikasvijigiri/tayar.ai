"""Synthetic-only PostgreSQL backup/restore rehearsal; no external DSN accepted."""
import secrets
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import psycopg

from app import ledger_storage
from app.restore_ledger import backup_digest, seal
from app.restore_gate import load_for_restore

DSN = "postgresql://postgres:ci-only@127.0.0.1:55433/"
CONTAINER = "tayar-auth-test"


def docker(*args, **kwargs):
    return subprocess.run(["docker", "exec", "-i", CONTAINER, *args],
                          check=True, **kwargs)


def run():
    started = time.perf_counter()
    with psycopg.connect(DSN + "postgres", autocommit=True) as source:
        a = source.execute("select public.provision_firebase_identity(%s)",
                           ("restore-fixture-a-" + str(uuid4()),)).fetchone()[0]
        b = source.execute("select public.provision_firebase_identity(%s)",
                           ("restore-fixture-b-" + str(uuid4()),)).fetchone()[0]
        q = source.execute("select id from public.questions limit 1").fetchone()[0]
        for learner in (a, b):
            source.execute("insert into public.attempts(user_id,question_id,is_correct,elapsed_ms) values(%s,%s,true,123)", (learner,q))
        # A real logical backup taken before deletion.
        backup_started = time.perf_counter()
        backup = docker("pg_dump", "-U", "postgres", "-Fc", "postgres", stdout=subprocess.PIPE).stdout
        backup_seconds = time.perf_counter() - backup_started
        request = uuid4()
        source.execute("select public.request_account_deletion(%s,%s)", (a,request))
        # Synthetic provider acknowledgement, not a real provider call.
        source.execute("insert into public.account_revocation_jobs(request_id,state) values(%s,'revoked') on conflict(request_id) do update set state='revoked',lease_id=null", (request,))
        assert source.execute("select private.erase_learner_history(%s)", (request,)).fetchone()[0] == "erased"
        # Capture the post-backup ledger independently of the backup bytes.
        ledger = source.execute("select d.id,d.user_id from private.account_erasure_receipts e join public.account_deletion_requests d on d.id=e.request_id where d.id=%s", (request,)).fetchall()
        assert ledger == [(request,a)]
        key = secrets.token_bytes(32)
        digest = backup_digest(backup)
        with tempfile.TemporaryDirectory() as directory:
            ledger_dir = Path(directory)
            blob = seal(
                [{"request_id": str(rid), "user_id": str(uid), "state": "erased"} for rid, uid in ledger],
                key,
                1,
                digest,
            )
            # Exercise the same immutable, fsync + hard-link storage boundary
            # used by production callers; direct temporary-file writes would
            # bypass conflict and durability checks.
            path = ledger_storage.persist(ledger_dir, blob, key, 1, digest)
            assert path.read_bytes() == blob
            entries = load_for_restore(
                ledger_dir, key, 1, backup, required_user_ids={str(a)}
            )
        ledger = [(entry["request_id"], entry["user_id"]) for entry in entries]
        subject = source.execute("select provider_subject from public.user_identities where app_user_id=%s and provider='firebase'", (a,)).fetchone()[0]
        docker("createdb", "-U", "postgres", "erasure_restore_test")
        try:
            restore_started = time.perf_counter()
            docker("pg_restore", "-U", "postgres", "--exit-on-error", "-d", "erasure_restore_test", input=backup)
            restore_seconds = time.perf_counter() - restore_started
            with psycopg.connect(DSN + "erasure_restore_test") as restored:
                assert restored.execute("select count(*) from public.attempts where user_id=%s",(a,)).fetchone()[0] == 1
                # Apply the independently captured ledger before permitting any API traffic.
                for rid, uid in ledger:
                    restored.execute("select public.request_account_deletion(%s,%s)", (uid,rid))
                    restored.execute("insert into public.account_revocation_jobs(request_id,state) values(%s,'revoked') on conflict(request_id) do update set state='revoked',lease_id=null", (rid,))
                    assert restored.execute("select private.erase_learner_history(%s)",(rid,)).fetchone()[0] == "erased"
                assert restored.execute("select count(*) from public.attempts where user_id=%s",(a,)).fetchone()[0] == 0
                assert restored.execute("select count(*) from public.attempts where user_id=%s",(b,)).fetchone()[0] == 1
                assert restored.execute("select access_state from public.app_users where id=%s",(a,)).fetchone()[0] == "deleted"
                try:
                    with restored.transaction():
                        restored.execute("select public.provision_firebase_identity(%s)",(subject,))
                    raise AssertionError("Deleted identity reprovisioned")
                except psycopg.Error as exc:
                    assert exc.sqlstate == "PT403"
            elapsed = time.perf_counter() - started
            print(
                "Actual pg_dump/pg_restore: signed ledger replay, unrelated history "
                f"and reprovision denial verified (backup_seconds={backup_seconds:.3f}, "
                f"restore_seconds={restore_seconds:.3f}, total_seconds={elapsed:.3f})."
            )
        finally:
            docker("dropdb", "-U", "postgres", "erasure_restore_test")


if __name__ == "__main__":
    run()
