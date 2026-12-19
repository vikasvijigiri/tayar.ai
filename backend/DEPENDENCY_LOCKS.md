# Hashed Python CI dependency locks

The GitHub Ubuntu x86-64 runners using CPython 3.12 install only prebuilt wheels from fully resolved locks. The locks include every runtime/development transitive dependency and SHA-256 of each selected wheel. The monitoring validator has its own minimal lock. The engineering audit has a combined development-and-audit-tool lock, and the pip-audit scanner runs from a separate hashed tool environment. The engineering lock must contain all development wheels unchanged, including their hashes. The direct requirement files remain the source of requested package versions, including extras, for other platforms and for dependency review.

## Refresh on a clean Linux x86-64 host running CPython 3.12

Review proposed updates and vulnerabilities first; use the configured trusted package index. Download only binary wheels and never reuse a dirty wheel directory. From the repository root:

```bash
work="$(mktemp -d)"
python -m pip download --only-binary=:all: -r backend/requirements.txt -d "$work/runtime"
python -m pip download --only-binary=:all: -r backend/requirements-dev.txt -d "$work/dev"
python -m pip download --only-binary=:all: -r monitoring/requirements.txt -d "$work/monitoring"
python backend/scripts/dependency_locks.py generate "$work/runtime" backend/requirements.txt backend/requirements-linux-x86_64-py312.lock
python backend/scripts/dependency_locks.py generate "$work/dev" backend/requirements-dev.txt backend/requirements-dev-linux-x86_64-py312.lock
python backend/scripts/dependency_locks.py generate "$work/monitoring" monitoring/requirements.txt monitoring/requirements-linux-x86_64-py312.lock
# Constrain inherited engineering dependencies to the exact development versions.
sed -E 's/ --hash=sha256:[0-9a-f]+$//;s/\[[^]]+\]==/==/' backend/requirements-dev-linux-x86_64-py312.lock > "$work/dev-constraints.txt"
python -m pip download --only-binary=:all: -c "$work/dev-constraints.txt" -r audits/engineering/python-ci-requirements.txt -d "$work/engineering"
python -m pip download --only-binary=:all: -r audits/engineering/pip-audit-requirements.txt -d "$work/pip-audit"
python backend/scripts/dependency_locks.py generate "$work/engineering" audits/engineering/python-ci-requirements.txt audits/engineering/python-ci-linux-x86_64-py312.lock
python backend/scripts/dependency_locks.py generate "$work/pip-audit" audits/engineering/pip-audit-requirements.txt audits/engineering/pip-audit-linux-x86_64-py312.lock
python backend/scripts/dependency_locks.py verify
```

In fresh virtual environments, install each lock with `python -m pip install --require-hashes --only-binary=:all: -r <lock>` and run `python -m pip check` plus the usual application tests. The lock verifier checks exact direct requirements, rejects ambiguous pins/duplicate entries, and requires development to include the identical runtime wheel set and engineering to include the identical development wheel set. Pip independently resolves dependencies and checks each downloaded wheel against its hash.

Commit the lock changes and review changed versions/hashes together. Never "fix" a hash mismatch by disabling hash verification. Investigate changed artifacts or intentionally regenerate after review. The hashes are scoped to Linux x86-64 CPython 3.12; a platform change requires its own lock and CI validation, not reuse of these files.

Currently migrated workflows: Fast feedback (backend contracts), Firebase emulator acceptance, Monitoring Config CI, Staging load test, Backend CI, Quality Gates (Python), Engineering Audit (Python and local API), and Dependency audit (Python). Dependency audit scans the exact resolved development, engineering and scanner versions using `pip-audit --require-hashes --disable-pip`; Quality Gates scans the exact runtime lock. This avoids a fresh dependency resolution in the audit. The hash-verified installation step, not the audit service, verifies downloaded wheel bytes. Devcontainer, native Perfetto, other workflow environments, container builds and npm dependencies remain separate work. This is installation-integrity hardening, not a claim that all dependencies are free of vulnerabilities; keep dependency audits active.
