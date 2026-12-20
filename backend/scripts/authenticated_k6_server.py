"""Dedicated local-only Firebase emulator bootstrap for real HTTP load tests.

This is a CI test harness, never a deploy entrypoint. It supplies explicit
anonymous emulator credentials; app routes, token verification and Firestore
repository are the production implementation.
"""
from __future__ import annotations

import json
import os
from collections.abc import Mapping

import firebase_admin
import uvicorn
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials

PROJECT = "demo-tayar-perf"
HOST = "127.0.0.1"
PORT = 8178
EXPECTED = {
    "APP_ENVIRONMENT": "ci-emulator",
    "FIREBASE_PROJECT_ID": PROJECT,
    "GCLOUD_PROJECT": PROJECT,
    "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099",
    "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080",
    "DATA_BACKEND": "firestore",
    "FIREBASE_AUTH_ENABLED": "true",
    "LEARNER_SERVICES_ENABLED": "true",
}
FORBIDDEN = (
    "FIREBASE_SERVICE_ACCOUNT_JSON", "GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_OAUTH_ACCESS_TOKEN",
    "FIREBASE_TOKEN", "FIREBASE_STAGING_PROJECT_ID", "FIREBASE_PRODUCTION_PROJECT_ID",
    "GCP_PROJECT", "SUPABASE_URL", "SUPABASE_ANON_KEY", "SUPABASE_SERVICE_ROLE_KEY",
    "GROQ_API_KEY", "GEMINI_API_KEY", "CEREBRAS_API_KEY", "RENDER", "RENDER_SERVICE_ID"
)
QUESTION_ID = "f4b00000-0000-4000-8000-000000000001"
QUESTION = {
    "exam_id": "rrb_ntpc",
    "topic_id": "synthetic-arithmetic",
    "topic_name": "Synthetic arithmetic",
    "question_text": "Synthetic CI fixture: What is 2 + 2?",
    "options": ["4", "5", "6", "7"],
    "answer_key": "A",
    "source_document": "Synthetic test fixture; not an actual examination question",
    "source_page": "1",
    "active": True,
    "source_verified": True,
}


class EmulatorCredentials(credentials.Base):
    def get_credential(self):
        return AnonymousCredentials()


def validate_environment(env: Mapping[str, str]) -> None:
    if any(env.get(key) != expected for key, expected in EXPECTED.items()):
        raise RuntimeError("Authenticated performance test requires the exact loopback demo environment")
    if env.get("GOOGLE_CLOUD_PROJECT") not in (None, "", PROJECT):
        raise RuntimeError("Cloud credentials, alternate projects and provider configuration prohibited")
    if env.get("FIREBASE_CONFIG"):
        try:
            supplied = json.loads(env["FIREBASE_CONFIG"])
        except ValueError:
            raise RuntimeError("A file-based or invalid Firebase config is prohibited") from None
        if not isinstance(supplied, dict) or supplied.get("projectId") != PROJECT:
            raise RuntimeError("An alternate Firebase config is prohibited")
    if any(env.get(key) for key in FORBIDDEN):
        raise RuntimeError("Cloud credentials, alternate projects and provider configuration prohibited")


def seed_isolated_fixture(db) -> None:
    # Refuse any existing test records rather than deleting or modifying them.
    # The dedicated CI emulator starts empty on every run.
    if any(db.collections()):
        raise RuntimeError("Authenticated performance test requires a fresh Firestore emulator")
    db.collection("questions").document(QUESTION_ID).set(QUESTION)


def main() -> None:
    validate_environment(os.environ)
    app = firebase_admin.initialize_app(EmulatorCredentials(), {"projectId": PROJECT})
    db = firestore.client(app=app)
    seed_isolated_fixture(db)
    # get_firebase_app() discovers the default SDK app. No route replacement,
    # token verifier mock, or direct database writes during the workload.
    uvicorn.run("app.main:app", host=HOST, port=PORT, access_log=False)


if __name__ == "__main__":
    main()
