#!/usr/bin/env bash
set -euo pipefail
export APP_ENVIRONMENT=qa-device-emulator FIREBASE_PROJECT_ID=demo-tayar-device GCLOUD_PROJECT=demo-tayar-device DATA_BACKEND=firestore FIREBASE_AUTH_ENABLED=true ENABLE_ATTEMPT_PREVIEW=false LEARNER_SERVICES_ENABLED=false
export NO_PROXY=127.0.0.1,localhost,10.0.2.2 no_proxy=127.0.0.1,localhost,10.0.2.2
cd backend
python - <<'PY'
import pathlib, traceback, asyncio
from scripts import qa_device_emulator_backend as harness
app = None
stage = "initialize"
try:
    app = harness.initialize()
    print("initialize passed", flush=True)
    stage = "seed"
    harness.seed(app)
    print("seed passed", flush=True)
    stage = "import"
    from app.main import app as api
    print("import passed", flush=True)
    stage = "readiness"
    import httpx
    async def verify():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api),base_url="http://127.0.0.1:8001") as c:
            r = await c.get("/health/ready")
            print("readiness_status", r.status_code)
            assert r.status_code == 200 and r.json()["dependencies"]["firestore"] == "connected"
            r = await c.get("/v1/config")
            assert r.status_code == 200 and r.json()["firebase_project_id"] == "demo-tayar-device"
    asyncio.run(verify())
    print("isolated backend readiness passed", flush=True)
except Exception as exc:
    print("failed_stage", stage, "exception_type", type(exc).__name__, flush=True)
    for frame in traceback.extract_tb(exc.__traceback__):
        print(pathlib.Path(frame.filename).name, frame.name, frame.lineno, flush=True)
    raise SystemExit(1) from None
finally:
    if app is not None:
        harness.firebase_admin.delete_app(app)
PY
