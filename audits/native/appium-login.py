"""Native unauthenticated login contract, via the Appium W3C HTTP API."""
import json
import urllib.request
import xml.etree.ElementTree as ET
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
    nodes = list(ET.fromstring(source).iter())
    for label in ("Continue", "Continue with Google"):
        matches = [node for node in nodes if label in (node.get("text"), node.get("content-desc"))]
        assert matches, f"Missing accessible action: {label}"
        parents = {child: parent for parent in nodes for child in parent}
        def actionable(node):
            while node is not None:
                if node.get("clickable") == "true" and node.get("enabled") == "true":
                    return True
                node = parents.get(node)
            return False
        assert any(actionable(node) for node in matches), f"Action not enabled or clickable: {label}"
    Path("qa-artifacts/native/appium-summary.json").write_text(json.dumps({
        "login_continue": "passed", "google_action": "passed", "accessible_action_labels": "passed"
    }))
finally:
    call("DELETE", f"/session/{session_id}")
