"""Run against an explicitly selected HTTPS deployment; never print credentials."""
import argparse
import json
import time
from urllib.parse import urlsplit

import httpx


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
            assert response.status_code == status, f"{path}: unexpected status {response.status_code}"
            assert response.headers.get("content-type", "").split(";")[0] == "application/json"
            body = response.json()
            if path == "/v1/config":
                assert {"id": "rrb_ntpc", "name": "RRB NTPC"} in body["supported_exams"]
                assert set(body["adaptive_metrics"]) == {"overall_accuracy", "last_5_accuracy", "weakness", "retention", "time_efficiency"}
                assert type(body["ai_enabled"]) is bool
                assert type(body["learner_services_enabled"]) is bool
                assert set(body) == {"supported_exams", "adaptive_metrics", "ai_enabled", "supabase_url", "supabase_anon_key", "learner_services_enabled"}
                body = {k: v for k, v in body.items() if k not in {"supabase_url", "supabase_anon_key"}}
            else:
                assert body == {"detail": "Firebase bearer token and legacy Supabase session are both required."}
            print(json.dumps({"path": path, "status": status, "elapsed_ms": round((time.monotonic()-started)*1000), "validated_body": body}))


if __name__ == "__main__":
    main()
