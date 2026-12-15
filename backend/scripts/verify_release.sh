#!/usr/bin/env bash
set -euo pipefail

# Run release-blocking checks in an isolated environment so test/lint tools
# do not become part of the deployed API runtime.
TEST_ENV="/tmp/tayar-release-checks"
python -m venv "$TEST_ENV"
"$TEST_ENV/bin/python" -m pip install --disable-pip-version-check --no-cache-dir -r requirements-dev.txt
"$TEST_ENV/bin/ruff" check app tests
"$TEST_ENV/bin/python" -m compileall -q app
# The runtime is Firebase/Firestore-only.  Keep the production image gate
# aligned with the migration-specific acceptance suite; historical Supabase
# contract tests remain available in the repository but must not block a
# Firebase deployment by requiring retired provider variables.
env -u FIREBASE_PROJECT_ID -u FIREBASE_SERVICE_ACCOUNT_JSON -u GOOGLE_APPLICATION_CREDENTIALS \
  PYTHONPATH=. DATA_BACKEND=firestore "$TEST_ENV/bin/python" -m pytest tests/test_firestore_backend.py -q
