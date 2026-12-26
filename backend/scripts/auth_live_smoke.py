"""Run against an explicitly selected HTTPS deployment; never print credentials."""
import argparse
import json
import time
from urllib.parse import urlsplit

import httpx


def validate_firestore_config(body):
    """Check the public Firestore contract without logging unexpected fields."""
    required_fields = {
        "supported_exams", "adaptive_metrics", "ai_enabled", "data_backend",
        "firebase_project_id", "learner_services_enabled",
    }
    if not isinstance(body, dict) or set(body) != required_fields:
        raise RuntimeError("Config fields do not match the Firestore contract.")
    exams = body["supported_exams"]
    if not isinstance(exams, list) or not any(
        isinstance(exam, dict) and exam == {
            "id": "rrb_ntpc", "name": "RRB NTPC", "status": "published",
        } for exam in exams
    ):
        raise RuntimeError("Published RRB NTPC exam is missing.")
    metrics = body["adaptive_metrics"]
    if not isinstance(metrics, list) or any(not isinstance(value, str) for value in metrics):
        raise RuntimeError("Invalid adaptive metrics.")
    if set(metrics) != {"overall_accuracy", "last_5_accuracy", "weakness", "retention", "time_efficiency"}:
        raise RuntimeError("Adaptive metric contract mismatch.")
    if (type(body["ai_enabled"]) is not bool or type(body["learner_services_enabled"]) is not bool
            or body["data_backend"] != "firestore"
            or not isinstance(body["firebase_project_id"], str)
            or not body["firebase_project_id"].strip()):
        raise RuntimeError("Firebase/Firestore configuration is incomplete.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    url = urlsplit(args.base_url)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        parser.error("Use a clean HTTPS deployment URL")
    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=90, follow_redirects=False) as client:
        for method, path, status in [
            ("GET", "/v1/config", 200), ("POST", "/v1/auth/link", 401)
        ]:
            started = time.monotonic()
            response = client.request(method, path)
            if response.status_code != status:
                raise RuntimeError(f"{path}: unexpected status {response.status_code}")
            if response.headers.get("content-type", "").split(";")[0] != "application/json":
                raise RuntimeError(f"{path}: expected JSON")
            body = response.json()
            if path == "/v1/config":
                validate_firestore_config(body)
            elif body != {"detail": "Firebase bearer token and legacy Supabase session are both required."}:
                raise RuntimeError("Anonymous account-link response mismatch.")
            print(json.dumps({"path": path, "status": status,
                              "elapsed_ms": round((time.monotonic()-started)*1000),
                              "contract_validated": True}))


if __name__ == "__main__":
    main()
