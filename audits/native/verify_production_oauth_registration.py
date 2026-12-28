"""Reject a production APK whose actual signer is not registered for Google login."""
import json
import re
import sys
from pathlib import Path

PACKAGE = "ai.tayar.adaptive"
PROJECT = "tayar-ai-9"
NUMBER = "1019590571254"
WEB_CLIENT = "1019590571254-v9ak211tps2dlstmbiiovh3vtb7jkv7c.apps.googleusercontent.com"
SHA1 = re.compile(r"(?:[0-9a-f]{40}|(?:[0-9a-f]{2}:){19}[0-9a-f]{2})", re.I)
LABEL = re.compile(
    r"^\s*(?:V[123](?:\.\d+)?\s+)?Signer(?:\s*#\d+)?\s*:?\s+"
    r"certificate\s+SHA[- ]?1(?:\s+(?:digest|fingerprint))?\s*:\s*(.*?)\s*$", re.I,
)


def fingerprint(report):
    values = [m.group(1) for line in report.splitlines() if (m := LABEL.fullmatch(line))]
    if len(values) != 1 or not SHA1.fullmatch(values[0]):
        raise ValueError("Expected one valid APK signer SHA-1 certificate digest")
    return values[0].replace(":", "").lower()


def verify(config, report):
    # Never include configuration contents, OAuth IDs or API keys in errors.
    signer = fingerprint(report)
    try:
        project = config["project_info"]
        if project["project_id"] != PROJECT or project["project_number"] != NUMBER:
            raise ValueError("Unexpected production Firebase project")
        clients = [
            client for client in config["client"]
            if client["client_info"]["android_client_info"]["package_name"] == PACKAGE
        ]
        if len(clients) != 1:
            raise ValueError("Expected one production Android app registration")
        client = clients[0]
        app_id = client["client_info"]["mobilesdk_app_id"]
        if not re.fullmatch(r"1:" + NUMBER + r":android:[a-zA-Z0-9]+", app_id):
            raise ValueError("Unexpected production Firebase Android app identity")
        oauth = client["oauth_client"]
        web = [item for item in oauth if item["client_type"] == 3]
        if len(web) != 1 or web[0]["client_id"] != WEB_CLIENT:
            raise ValueError("Expected production Google web OAuth registration")
        android = [item["android_info"] for item in oauth if item["client_type"] == 1]
        if not any(
            item["package_name"] == PACKAGE and SHA1.fullmatch(item["certificate_hash"])
            and item["certificate_hash"].replace(":", "").lower() == signer
            for item in android
        ):
            raise ValueError("APK signer is not registered for Google Android OAuth")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed production Firebase Android registration") from exc


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("Expected Firebase Android configuration file")
        try:
            config = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("Unable to read production Firebase Android configuration") from exc
        verify(config, sys.stdin.read())
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    print("Production APK signer matches the configured Google Android OAuth registration.")
