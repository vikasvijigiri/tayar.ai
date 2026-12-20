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
PRODUCTION_OAUTH_PREFIX = "1019590571254-"
WEB_CLIENT_ID_PATTERN = r"[0-9]+-[a-z0-9-]+\.apps\.googleusercontent\.com"

def decode_config(encoded):
    return json.loads(base64.b64decode(encoded, validate=True))

def web_client_ids(config):
    return {
        item["client_id"]
        for client in config["client"]
        for item in client.get("oauth_client", [])
        if item.get("client_type") == 3 and re.fullmatch(WEB_CLIENT_ID_PATTERN, item.get("client_id", ""))
    }

def validated_qa_config(production, qa, api_url):
    prod_info = production["project_info"]
    qa_info = qa["project_info"]
    for key in ("project_id", "project_number"):
        if not prod_info.get(key) or not qa_info.get(key) or str(prod_info[key]) == str(qa_info[key]):
            raise ValueError("QA must use a different Firebase project")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,62}", str(qa_info["project_id"])) or not re.fullmatch(r"[0-9]+", str(qa_info["project_number"])):
        raise ValueError("QA Firebase project identity is invalid")
    matching_clients = [
        client for client in qa["client"]
        if client.get("client_info", {}).get("android_client_info", {}).get("package_name") == PACKAGE
    ]
    if len(matching_clients) != 1:
        raise ValueError("QA Firebase config must have exactly one matching Android client")
    client = matching_clients[0]
    # The native app ID and Firebase project identity must agree. Google's
    # google-services Gradle plugin extracts default_web_client_id from
    # oauth_client entries of type 3 for the matching Android client.
    app_id = client["client_info"].get("mobilesdk_app_id", "")
    if not re.fullmatch(r"1:" + str(qa_info["project_number"]) + r":android:[a-zA-Z0-9]+", app_id):
        raise ValueError("QA Android app ID must belong to the QA Firebase project")
    oauth = [item for item in client.get("oauth_client", []) if item.get("client_type") == 3]
    if len(oauth) != 1:
        raise ValueError("QA Firebase config must have exactly one web OAuth client for this app")
    web_id = oauth[0].get("client_id", "")
    if not re.fullmatch(WEB_CLIENT_ID_PATTERN, web_id):
        raise ValueError("QA web OAuth client ID is invalid")
    if web_id in web_client_ids(production) or web_id.startswith(PRODUCTION_OAUTH_PREFIX) or web_id.startswith(str(prod_info["project_number"]) + "-"):
        raise ValueError("QA web OAuth registration must be separate from production")
    # The app's API base is embedded at bundle time. Require a dedicated HTTPS
    # origin, not the current production API, and prevent env-file injection.
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/?", api_url):
        raise ValueError("QA API must be an explicit HTTPS origin")
    parsed = urlsplit(api_url)
    host = (parsed.hostname or "").rstrip(".")
    if not host or host == PRODUCTION_API or host == "localhost" or "." not in host:
        raise ValueError("QA API must be a distinct non-production endpoint")
    return qa, api_url.rstrip("/"), web_id

def public_build_config(qa, web_client_id, settings):
    # Project identifiers and OAuth client IDs are public registration data,
    # not credentials. Obtain them from separately configured repository
    # variables and match the decoded native config before exporting them.
    project_id = settings["QA_PUBLIC_FIREBASE_PROJECT_ID"]
    project_number = settings["QA_PUBLIC_FIREBASE_PROJECT_NUMBER"]
    client_id = settings["QA_PUBLIC_GOOGLE_WEB_CLIENT_ID"]
    if (project_id != qa["project_info"]["project_id"]
        or project_number != str(qa["project_info"]["project_number"])
        or client_id != web_client_id):
        raise ValueError("Public QA registration must match native client config")
    return project_id, project_number, client_id


def main():
    try:
        qa, api, web_client_id = validated_qa_config(
            decode_config(os.environ["GOOGLE_SERVICES_JSON_B64"]),
            decode_config(os.environ["QA_GOOGLE_SERVICES_JSON_B64"]),
            os.environ["QA_API_BASE_URL"],
        )
        project_id, project_number, public_client_id = public_build_config(qa, web_client_id, os.environ)
    except (KeyError, ValueError, TypeError, AttributeError):
        raise SystemExit("Dedicated QA Firebase configuration or QA API origin is missing or invalid") from None
    path = Path("mobile/google-services.json")
    # Create directly with owner-only permissions; never overwrite a checked-in
    # file or follow a symlink. Android client config is needed for Gradle.
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "w", encoding="utf-8") as config_file:
        json.dump(qa, config_file)
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as out:
        out.write(
            f"EXPO_PUBLIC_API_BASE_URL={api}\n"
            "EXPO_PUBLIC_AUTH_ENVIRONMENT=qa\n"
            f"EXPO_PUBLIC_FIREBASE_PROJECT_ID={project_id}\n"
            f"EXPO_PUBLIC_FIREBASE_PROJECT_NUMBER={project_number}\n"
            f"EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID={public_client_id}\n"
            "AUTH_QA_CONFIG_VERIFIED=true\n"
        )
    print("Distinct QA Firebase project, web OAuth registration and API origin validated. No credentials printed.")

if __name__ == "__main__":
    main()
