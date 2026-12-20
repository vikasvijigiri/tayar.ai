#!/usr/bin/env bash
set -euo pipefail

echo "==> Installing backend development dependencies"
python -m venv backend/.venv
backend/.venv/bin/python -c 'import platform,sys; assert sys.version_info[:2] == (3,12) and platform.system() == "Linux" and platform.machine() == "x86_64", "Verified development lock requires Linux x86_64 / Python 3.12"'
backend/.venv/bin/python -m pip install --require-hashes --only-binary=:all: -r backend/requirements-dev-linux-x86_64-py312.lock

echo "==> Installing locked mobile dependencies"
npm --prefix mobile ci --no-audit --no-fund

echo "==> Tayar.ai cloud workspace is ready"
echo "API: cd backend && ../backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"
echo "Mobile checks: cd mobile && npm run typecheck && npm test"
echo "Android UI tests run on a hosted emulator in GitHub Actions."
