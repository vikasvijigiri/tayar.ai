"""Submit an explicitly supplied APK to a trusted MobSF server; never print credentials."""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import requests

parser = argparse.ArgumentParser()
parser.add_argument("apk", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
base = os.environ["MOBSF_URL"].rstrip("/")
url = urlsplit(base)
if url.scheme != "https" and not (url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1"}):
    raise SystemExit("MobSF must use HTTPS or loopback")
headers = {"Authorization": os.environ["MOBSF_API_KEY"]}
with args.apk.open("rb") as handle:
    response = requests.post(base + "/api/v1/upload", headers=headers, files={"file": (args.apk.name, handle, "application/vnd.android.package-archive")}, timeout=120, allow_redirects=False)
response.raise_for_status()
upload = response.json()
if not upload.get("hash"):
    raise SystemExit("Missing scanner hash")
response = requests.post(base + "/api/v1/scan", headers=headers, data={"hash": upload["hash"]}, timeout=900, allow_redirects=False)
response.raise_for_status()
response = requests.post(base + "/api/v1/report_json", headers=headers, data={"hash": upload["hash"]}, timeout=120, allow_redirects=False)
response.raise_for_status()
report = response.json()
if not report or report.get("error") or not report.get("appsec"):
    raise SystemExit("Missing MobSF report")
args.output.parent.mkdir(parents=True, exist_ok=True)
# Keep this on the private temp filesystem only. The public summary is generated
# separately from whitelisted fields, without titles or detailed descriptions.
manifest = report.get("manifest_analysis", {})
if not isinstance(manifest, dict) or not isinstance(manifest.get("manifest_findings"), list):
    raise SystemExit("Missing Android manifest analysis")
manifest_findings = manifest["manifest_findings"]
args.output.write_text(json.dumps({
    "appsec": report["appsec"],
    "manifest_findings": manifest_findings,
}, indent=2))
if report.get("package_name") != "ai.tayar.adaptive":
    raise SystemExit("Unexpected Android package in MobSF report")
print(json.dumps({"status": "report_received", "package": "ai.tayar.adaptive"}))
