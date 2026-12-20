"""Native unauthenticated login contract, via the Appium W3C HTTP API."""
import base64
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "http://127.0.0.1:4723"
PACKAGE = "ai.tayar.adaptive"
HEADING = "Your exam journey starts here"
ACTIONS = ("Continue", "Continue with Google")
MAX_SCROLLS = 8


def call(method, path, body=None):
    request = urllib.request.Request(BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)["value"]


def visible(node):
    bounds = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds", ""))
    if node.get("package") != PACKAGE or node.get("displayed") != "true" or not bounds:
        return False
    left, top, right, bottom = map(int, bounds.groups())
    return right > left and bottom > top


def labelled(root, label):
    return [node for node in root.iter() if visible(node) and
            label in (node.get("text"), node.get("content-desc"))]


def actionable(root, label):
    parents = {child: parent for parent in root.iter() for child in parent}
    for node in labelled(root, label):
        while node is not None and visible(node):
            if node.get("clickable") == "true" and node.get("enabled") == "true":
                return True
            node = parents.get(node)
    return False


def scroll_area(root):
    regions = []
    for node in root.iter():
        if node.get("scrollable") != "true" or not visible(node):
            continue
        left, top, right, bottom = map(int, re.findall(r"\d+", node.get("bounds")))
        width, height = right - left, bottom - top
        # A full-screen gesture on an edge-to-edge app may begin over system navigation.
        dx, dy = width // 10, height // 10
        regions.append({"left": left + dx, "top": top + dy, "width": width - 2 * dx, "height": height - 2 * dy})
    assert regions, "Login scroll surface is not visible"
    return max(regions, key=lambda region: region["width"] * region["height"])


def find_action(label, get_root, scroll_down):
    """Discover each action in the real viewport, not an off-screen hierarchy."""
    root = get_root()
    for count in range(MAX_SCROLLS + 1):
        if actionable(root, label):
            return count
        if count < MAX_SCROLLS:
            scroll_down(scroll_area(root))
            root = get_root()
    assert labelled(root, label), f"Missing visible accessible action after bounded scroll: {label}"
    raise AssertionError(f"Action not enabled or clickable: {label}")


def main():
    session = call("POST", "/session", {"capabilities": {"alwaysMatch": {
        "platformName": "Android", "appium:automationName": "UiAutomator2",
        "appium:deviceName": "Android", "appium:appPackage": PACKAGE,
        "appium:noReset": True, "appium:autoLaunch": False,
        "appium:newCommandTimeout": 120,
    }}})
    session_id = session["sessionId"]
    try:
        path = f"/session/{session_id}"

        def get_root():
            return ET.fromstring(call("GET", path + "/source"))

        def scroll_down(region):
            call("POST", path + "/execute/sync", {
                "script": "mobile: scrollGesture",
                "args": [{**region, "direction": "down", "percent": 0.65}],
            })
            time.sleep(0.35)

        deadline = time.monotonic() + 45
        while not labelled(get_root(), HEADING):
            assert time.monotonic() < deadline, "Clean login heading did not render"
            time.sleep(0.25)

        scrolls = {label: find_action(label, get_root, scroll_down) for label in ACTIONS}
        Path("qa-artifacts/native/appium-summary.json").write_text(json.dumps({
            "login_continue": "passed", "google_action": "passed",
            "accessible_action_labels": "passed", "scrolls_to_actions": scrolls,
        }))
    except Exception:
        # Capture only this clean, unauthenticated login state for actionable failures.
        try:
            evidence = Path("qa-artifacts/native")
            evidence.mkdir(parents=True, exist_ok=True)
            (evidence / "appium-failure.xml").write_text(call("GET", path + "/source"))
            (evidence / "appium-failure.png").write_bytes(base64.b64decode(call("GET", path + "/screenshot"), validate=True))
        except Exception as error:
            print(f"Unable to capture Appium failure evidence: {type(error).__name__}")
        raise
    finally:
        call("DELETE", f"/session/{session_id}")


if __name__ == "__main__":
    main()
