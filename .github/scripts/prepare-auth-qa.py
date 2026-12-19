#!/usr/bin/env python3
"""Restore only a distinct, explicitly configured native QA Firebase project."""
import base64
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

PACKAGE = "ai.tayar.adaptive"
PRODUCTION_API = "tayar-ai-api.onrender.com"

def decode_config(encoded):
    return json.loads(base64.b64decode(encoded, validate=True))

def validated_qa_config(production, qa, api_url):
    prod_info = production["project_info"]
    qa_info = qa["project_info"]
    for key in ("project_id", "project_number"):
        if not prod_info.get(key) or not qa_info.get(key) or str(prod_info[key]) == str(qa_info[key]):
            raise ValueError("QA must use a different Firebase project")
    matching_clients = [
        client for client in qa["client"]
        if client.get("client_info", {}).get("android_client_info", {}).get("package_name") == PACKAGE
    ]
    if len(matching_clients) != 1:
        raise ValueError("QA Firebase config must have exactly one matching Android client")
    # The app's API base is embedded at bundle time. Require a dedicated HTTPS
    # origin, not the current production API, and prevent env-file injection.
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/?", api_url):
        raise ValueError("QA API must be an explicit HTTPS origin")
    parsed = urlsplit(api_url)
    host = (parsed.hostname or "").rstrip(".")
    if not host or host == PRODUCTION_API or host == "localhost" or "." not in host:
        raise ValueError("QA API must be a distinct non-production endpoint")
    return qa, api_url.rstrip("/")

def main():
    try:
        qa, api = validated_qa_config(
            decode_config(os.environ["GOOGLE_SERVICES_JSON_B64"]),
            decode_config(os.environ["QA_GOOGLE_SERVICES_JSON_B64"]),
            os.environ["QA_API_BASE_URL"],
        )
    except (KeyError, ValueError, TypeError, AttributeError):
        raise SystemExit("Dedicated QA Firebase configuration or QA API origin is missing or invalid") from None
    path = Path("mobile/google-services.json")
    path.write_text(json.dumps(qa), encoding="utf-8")
    path.chmod(0o600)
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as out:
        out.write(f"EXPO_PUBLIC_API_BASE_URL={api}\nAUTH_QA_CONFIG_VERIFIED=true\n")
    print("Distinct QA Firebase project and configured QA API origin validated. No credentials printed.")

if __name__ == "__main__":
    main()
