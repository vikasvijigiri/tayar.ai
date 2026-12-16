# Disaster recovery

Status: Sprint 1 engineering candidate. Production recovery is not certified
until an owner-approved backup inventory, retention policy, and cloud restore
execution are recorded.

## Implemented controls

- Restore erasure ledgers are signed, generation-bound, digest-bound, and
  persisted through the immutable `ledger_storage` boundary.
- Ledger reads reject symlinks and non-regular files; conflicting immutable
  snapshots fail closed.
- The PostgreSQL rehearsal replays the signed ledger before restored traffic,
  verifies erased-user history is absent, preserves another learner's history,
  and rejects deleted-identity reprovisioning.
- The rehearsal records backup, restore, and total elapsed seconds so RTO
  evidence is measured rather than inferred.

## Rehearsal command

Run only against the disposable CI PostgreSQL container:

```text
PYTHONPATH=backend python backend/scripts/erasure_restore_rehearsal.py
```

The script must never receive a production DSN. It uses the fixed CI-only
container endpoint and an isolated restore database.

## Owner/cloud evidence still required

- Firebase/Firestore backup inventory and retention duration.
- A measured cloud restore with timestamps for the approved RPO (24 hours) and
  RTO (60 minutes) targets.
- Rollback decision, traffic-release gate, and post-restore monitoring evidence.
- Independent reviewer and owner sign-off on the restore evidence.

Until those records exist, this document must not be used as a production
availability or recovery certification.
