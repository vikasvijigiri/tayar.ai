"""Native unauthenticated login contract, via the Appium W3C HTTP API."""
import base64
import json
import re
import subprocess
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "http://127.0.0.1:4723"
PACKAGE = "ai.tayar.adaptive"
HEADING = "Your exam journey starts here"
ACTIONS = ("Continue", "Continue with Google")
MAX_SCROLLS = 8
MIN_TARGET_DP = 48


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
            label in (" ".join((node.get("text") or "").split()),
                      " ".join((node.get("content-desc") or "").split()))]


def action_bounds(root, label):
    """Use the closest clickable ancestor, never unrelated screen bounds."""
    parents = {child: parent for parent in root.iter() for child in parent}
    for node in labelled(root, label):
        while node is not None and visible(node):
            if node.get("clickable") == "true":
                if node.get("enabled") == "true":
                    yield tuple(map(int, re.findall(r"\d+", node.get("bounds"))))
                break
            node = parents.get(node)


def actionable(root, label):
    return next(action_bounds(root, label), None) is not None


def effective_density(output):
    """Read one physical density and at most one effective adb override."""
    values = {}
    for line in output.splitlines():
        match = re.fullmatch(r"(Physical|Override) density: ([1-9][0-9]*)", line.strip())
        if not match or match[1] in values:
            raise ValueError("Invalid or ambiguous Android display density")
        values[match[1]] = int(match[2])
    if "Physical" not in values:
        raise ValueError("Missing physical Android display density")
    return values.get("Override", values["Physical"])


def measured_target(root, label, density):
    if type(density) is not int or density <= 0:
        raise ValueError("Android density must be a positive integer")
    for left, top, right, bottom in action_bounds(root, label):
        width, height = right - left, bottom - top
        if min(width, height) * 160 >= MIN_TARGET_DP * density:
            return {"width_dp": round(width * 160 / density, 2),
                    "height_dp": round(height * 160 / density, 2)}
    return None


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


def find_action(label, get_root, scroll_down, *, density=None, dimensions=None):
    """Discover each action in the real viewport, not an off-screen hierarchy."""
    root = get_root()
    saw_undersized = False
    for count in range(MAX_SCROLLS + 1):
        if actionable(root, label):
            if density is None:
                return count
            target = measured_target(root, label, density)
            if target is not None:
                if dimensions is not None:
                    dimensions[label] = target
                return count
            saw_undersized = True
        if count < MAX_SCROLLS:
            scroll_down(scroll_area(root))
            root = get_root()
    if saw_undersized:
        raise AssertionError(f"No enabled, visible {MIN_TARGET_DP}dp touch target: {label}")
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

        density = effective_density(subprocess.run(
            ["adb", "shell", "wm", "density"], check=True,
            capture_output=True, text=True, timeout=30,
        ).stdout)
        dimensions = {}
        scrolls = {label: find_action(label, get_root, scroll_down,
                                      density=density, dimensions=dimensions)
                   for label in ACTIONS}
        Path("qa-artifacts/native/appium-summary.json").write_text(json.dumps({
            "login_continue": "passed", "google_action": "passed",
            "accessible_action_labels": "passed", "scrolls_to_actions": scrolls,
            "login_touch_targets": "passed", "display_density_dpi": density,
            "minimum_target_dp": MIN_TARGET_DP, "measured_targets": dimensions,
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

