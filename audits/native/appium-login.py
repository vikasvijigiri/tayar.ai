"""Native unauthenticated login contract, via the Appium W3C HTTP API."""
import json
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:4723"


def call(method, path, body=None):
    request = urllib.request.Request(BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)["value"]


session = call("POST", "/session", {"capabilities": {"alwaysMatch": {
    "platformName": "Android", "appium:automationName": "UiAutomator2",
    "appium:deviceName": "Android", "appium:appPackage": "ai.tayar.adaptive",
    "appium:noReset": True, "appium:autoLaunch": False,
    "appium:newCommandTimeout": 120,
}}})
session_id = session["sessionId"]
try:
    source = call("GET", f"/session/{session_id}/source")
    assert "Continue" in source, "Missing continue action"
    assert "Continue with Google" in source, "Missing Google action"
    Path("qa-artifacts/native/appium-summary.json").write_text(json.dumps({
        "login_continue": "passed", "google_action": "passed"
    }))
finally:
    call("DELETE", f"/session/{session_id}")
