"""CI-only real backend against isolated Firebase Auth/Firestore emulators.

No routes are patched or mocked. Both Firebase SDKs use anonymous emulator
credentials and the app is bound to CI host loopback, never to a public origin.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import firebase_admin
import uvicorn
from firebase_admin import auth, credentials, firestore
from google.auth.credentials import AnonymousCredentials

PROJECT = "demo-tayar-device"
PHONE = "+916000000000"  # Synthetic emulator identity; never sent to a provider.
QUESTION = "a2000000-0000-4000-8000-000000000001"
ENVIRONMENT = {
    "APP_ENVIRONMENT": "qa-device-emulator",
    "FIREBASE_PROJECT_ID": PROJECT,
    "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099",
    "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080",
    "GCLOUD_PROJECT": PROJECT,
    "DATA_BACKEND": "firestore",
    "FIREBASE_AUTH_ENABLED": "true",
    "ENABLE_ATTEMPT_PREVIEW": "false",
    "LEARNER_SERVICES_ENABLED": "false",
}
FORBIDDEN = (
    "FIREBASE_SERVICE_ACCOUNT_JSON", "GOOGLE_APPLICATION_CREDENTIALS",
    "FIREBASE_PRODUCTION_PROJECT_ID", "FIREBASE_STAGING_PROJECT_ID",
    "SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY",
    "GROQ_API_KEY", "GEMINI_API_KEY", "CEREBRAS_API_KEY",
)


def require_isolation(environ: dict[str, str]) -> None:
    if any(environ.get(key) != value for key, value in ENVIRONMENT.items()):
        raise RuntimeError("Exact isolated device emulator configuration required")
    # firebase emulators:exec injects JSON for the demo project. Accept only
    # that project; the Admin SDK is initialized with explicit options below.
    if environ.get("FIREBASE_CONFIG"):
        try:
            supplied = json.loads(environ["FIREBASE_CONFIG"])
        except (ValueError, TypeError):
            raise RuntimeError("Invalid or file-based Firebase config prohibited") from None
        if not isinstance(supplied, dict) or supplied.get("projectId") != PROJECT:
            raise RuntimeError("Alternate Firebase config prohibited")
    if environ.get("GOOGLE_CLOUD_PROJECT") not in (None, "", PROJECT) or any(environ.get(key) for key in FORBIDDEN):
        raise RuntimeError("Cloud/provider credentials and alternate routing are prohibited")


class EmulatorCredentials(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()


def initialize():
    require_isolation(dict(os.environ))
    return firebase_admin.initialize_app(EmulatorCredentials(), {"projectId": PROJECT, "httpTimeout": 10})


def seed(app) -> None:
    db = firestore.client(app=app)
    if list(db.collection("users").limit(1).stream()):
        raise RuntimeError("Isolated emulator already contains a learner")
    # An independently checkable synthetic arithmetic fixture only. The exact
    # code run still uses the production grading and answer-persistence paths.
    db.collection("questions").document(QUESTION).set({
        "id": QUESTION, "exam_id": "rrb_ntpc", "topic_id": "arithmetic",
        "question_text": "What is 2 + 2?", "options": ["A) 4", "B) 5", "C) 6", "D) 7"],
        "answer_key": "A", "solution_steps": ["2 + 2 = 4."],
        "source_document": "Synthetic arithmetic QA fixture", "source_page": "1",
        "source_verified": True, "difficulty": 1, "syllabus_weight": 1.0, "active": True,
    })


def verify_persisted_journey(app) -> dict:
    user = auth.get_user_by_phone_number(PHONE, app=app)
    db = firestore.client(app=app)
    users = list(db.collection("users").stream())
    if len(users) != 1 or users[0].id != user.uid:
        raise RuntimeError("Expected one stable, provider-bound learner")
    learner = users[0].to_dict() or {}
    if learner.get("provider") != "firebase" or learner.get("access_state") != "active":
        raise RuntimeError("Learner was not onboarded through the real Firebase route")
    attempts = list(users[0].reference.collection("attempts").stream())
    if len(attempts) != 1:
        raise RuntimeError("Expected one persisted practice answer")
    attempt = attempts[0].to_dict() or {}
    if (attempt.get("user_id") != user.uid or attempt.get("question_id") != QUESTION
            or attempt.get("answer_given") != "A" or attempt.get("is_correct") is not True):
        raise RuntimeError("Persisted answer does not match the synthetic device journey")
    return {"firebase_auth_emulator": "passed", "firestore_onboarding": "passed", "persisted_attempt": "passed", "learner_count": 1, "attempt_count": 1}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("serve", "verify"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    app = initialize()
    try:
        if args.mode == "serve":
            seed(app)
            # Import after the dedicated Admin SDK has been initialized.
            from app.main import app as api

            uvicorn.run(api, host="127.0.0.1", port=8001, log_level="warning", access_log=False)
        else:
            if args.output is None:
                raise RuntimeError("Evidence output path required")
            result = verify_persisted_journey(app)
            args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    finally:
        firebase_admin.delete_app(app)


if __name__ == "__main__":
    main()
