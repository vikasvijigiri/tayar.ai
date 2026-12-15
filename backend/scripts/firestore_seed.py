"""Seed verified question documents into Firestore.

Usage: FIRESTORE_SEED_FILE=questions.json python scripts/firestore_seed.py
The JSON file must contain an array of question objects. Credentials are read
only through the Firebase Admin environment configuration.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from firebase_admin import firestore

from app.firebase_auth import get_firebase_app


def main() -> None:
    path = os.getenv("FIRESTORE_SEED_FILE", "firestore/questions.json")
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise SystemExit("Seed file must contain a JSON array")
    db = firestore.client(app=get_firebase_app())
    batch = db.batch()
    count = 0
    for record in records:
        if not isinstance(record, dict) or not record.get("id"):
            raise SystemExit("Every question must be an object with an id")
        required = {"exam_id", "question_text", "options", "answer_key", "source_document", "source_page"}
        if not required.issubset(record):
            raise SystemExit(f"Question {record.get('id')} is missing required fields")
        ref = db.collection("questions").document(str(record["id"]))
        batch.set(ref, {**record, "active": True, "source_verified": True}, merge=True)
        count += 1
        if count % 400 == 0:
            batch.commit()
            batch = db.batch()
    if count % 400:
        batch.commit()
    print(f"Seeded {count} verified Firestore questions")


if __name__ == "__main__":
    main()
