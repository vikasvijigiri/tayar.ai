"""Measure warmed native login motion separately from process launch.

Only an empty phone field is used. An empty Continue press must produce the
local validation message before the timed sample; no credentials or SMS calls.
This is diagnostic evidence, not a physical-device performance certification.
"""
import json
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ROOT / "qa-artifacts/native"
PACKAGE = "ai.tayar.adaptive"
VALIDATION = "Enter your 10-digit Indian mobile number."
TRACE = "/data/misc/perfetto-traces/tayar-warm-login.perfetto-trace"
HEADING = "Your exam journey starts here"
MIN_FRAMES = 50


def adb(*args, timeout=40):
    return subprocess.run(["adb", *args], check=True, text=True,
                          capture_output=True, timeout=timeout).stdout


def root_snapshot():
    adb("shell", "uiautomator", "dump", "/sdcard/tayar-warm-login.xml")
    try:
        return ET.fromstring(adb("exec-out", "cat", "/sdcard/tayar-warm-login.xml"))
    finally:
        adb("shell", "rm", "-f", "/sdcard/tayar-warm-login.xml")


def bounds_of(node):
    match = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds",""))
    if node.get("package") != PACKAGE or node.get("displayed","true") != "true" or not match:
        return None
    left,top,right,bottom = map(int,match.groups())
    return (left,top,right,bottom) if right>left and bottom>top else None


def labelled(root, label):
    return [node for node in root.iter() if bounds_of(node) and
            label in (" ".join((node.get("text") or "").split()),
                      " ".join((node.get("content-desc") or "").split()))]


def continue_center(root):
    if not labelled(root, HEADING):
        raise ValueError("Expected unauthenticated login heading")
    parents = {child:parent for parent in root.iter() for child in parent}
    for node in labelled(root,"Continue"):
        while node is not None and bounds_of(node):
            if node.get("clickable")=="true":
                if node.get("enabled")=="true":
                    left,top,right,bottom=bounds_of(node)
                    return (left+right)//2, (top+bottom)//2
                break
            node=parents.get(node)
    raise ValueError("Expected visible enabled Continue button")


def scroll_area(root):
    areas=[bounds_of(node) for node in root.iter()
           if node.get("scrollable")=="true" and bounds_of(node)]
    if not areas:
        return None
    left,top,right,bottom=max(areas,key=lambda b:(b[2]-b[0])*(b[3]-b[1]))
    return {"left":left,"top":top,"width":right-left,"height":bottom-top}


def parse_gfxinfo(raw):
    """Parse exact Android summary counters; never guess missing frame metrics."""
    def value(pattern):
        matches = re.findall(pattern, raw, flags=re.MULTILINE)
        return int(matches[0]) if len(matches) == 1 else None
    frames = value(r"^\s*Total frames rendered:\s*(\d+)\s*$")
    janky = value(r"^\s*Janky frames:\s*(\d+)(?:\s*\([^)]*\))?\s*$")
    p95 = value(r"^\s*95th percentile:\s*(\d+)\s*ms\s*$")
    if frames is None or janky is None or p95 is None or not 0 <= janky <= frames:
        return {"status": "unavailable", "reason": "Missing or inconsistent Android summary"}
    ratio = round(janky/frames,4) if frames else None
    status = "measured" if frames >= MIN_FRAMES else "insufficient_samples"
    return {"status": status, "frames": frames, "janky_frames": janky,
            "janky_fraction": ratio, "p95_ms": p95,
            "diagnostic_target": {"min_frames": MIN_FRAMES, "janky_fraction_max":0.05,
                                  "p95_ms_max":17, "refresh_hz":60},
            "diagnostic_target_met": (ratio <= 0.05 and p95 <= 17) if status=="measured" else None}


def snapshot_gfx(label):
    raw = adb("shell", "dumpsys", "gfxinfo", PACKAGE)
    (NATIVE / f"warm-{label}-gfxinfo.txt").write_text(raw)
    return parse_gfxinfo(raw)


def renderer_profile():
    """Record only relevant renderer lines, not an unfiltered system dump."""
    try:
        dump = adb("shell", "dumpsys", "SurfaceFlinger")
        lines = [line.strip()[:300] for line in dump.splitlines()
                 if re.match(r"^\s*(GLES:|RenderEngine[^:]*:)", line, re.I)]
        return {"emulator": adb("shell", "getprop", "ro.kernel.qemu").strip() == "1",
                "renderer": lines[:12],
                "software_renderer_detected": (any(re.search(r"swiftshader|llvmpipe|software rasterizer", line, re.I) for line in lines) if lines else None)}
    except (subprocess.SubprocessError, OSError):
        return {"status": "unavailable"}


def press_sequence(x, y):
    for _ in range(10):
        adb("shell", "input", "swipe", str(x), str(y), str(x), str(y), "125")
        time.sleep(0.16)


def main():
    NATIVE.mkdir(parents=True, exist_ok=True)
    root = root_snapshot()
    point = continue_center(root)
    # A clean reset and local validation make the repeated taps safe and deterministic.
    adb("shell", "input", "tap", str(point[0]), str(point[1]))
    time.sleep(0.6)
    root = root_snapshot()
    if not labelled(root, VALIDATION):
        raise ValueError("Empty-number validation not observed; refusing repeated presses")
    x, y = continue_center(root)
    time.sleep(0.8)
    adb("shell", "dumpsys", "gfxinfo", PACKAGE, "reset")
    adb("shell", "rm", "-f", TRACE)
    with (ROOT/"audits/native/login-trace.pbtxt").open("r") as config:
        trace = subprocess.Popen(["adb", "shell", f"perfetto --txt -c - -o {TRACE}"],
                                 stdin=config, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        try:
            time.sleep(1.2)
            # Stationary short presses exercise both press-in and release on
            # the actual Continue target without initiating authentication.
            press_sequence(x, y)
            trace.wait(timeout=25)
            if trace.returncode:
                raise RuntimeError("Warm Perfetto capture failed")
        finally:
            if trace.poll() is None:
                trace.kill()
                trace.wait()
    press_frames = snapshot_gfx("press")
    adb("pull", TRACE, str(NATIVE/"login-warm.perfetto-trace"))
    adb("shell", "rm", "-f", TRACE)
    subprocess.run(["python3", str(ROOT/"audits/native/analyze-perfetto.py"),
                    str(NATIVE/"login-warm.perfetto-trace"),
                    str(NATIVE/"perfetto-warm-summary.json"),
                    "warmed unauthenticated Continue press/release"],check=True,timeout=90)
    # Repeat the identical gesture without capture overhead. Retain all samples;
    # never pick the best run as the acceptance result.
    untraced=[]
    for index in range(2):
        repeat_root=root_snapshot()
        if not labelled(repeat_root,VALIDATION):
            raise ValueError("Local validation disappeared before untraced repeat")
        x,y=continue_center(repeat_root)
        time.sleep(0.8)
        adb("shell", "dumpsys", "gfxinfo", PACKAGE, "reset")
        press_sequence(x,y)
        time.sleep(0.6)
        untraced.append(snapshot_gfx(f"press-untraced-{index+1}"))
    # Measure actual scroll gestures separately, not mixed into press timings.
    root = root_snapshot()
    if not labelled(root, VALIDATION):
        raise ValueError("Local validation disappeared during warm scenario")
    region = scroll_area(root)
    scroll_frames={"status":"not_applicable","reason":"No scrollable content in this viewport"}
    scroll_count=0
    if region:
        cx = region["left"]+region["width"]//2
        y_top = region["top"]+region["height"]*35//100
        y_bottom = region["top"]+region["height"]*65//100
        adb("shell", "dumpsys", "gfxinfo", PACKAGE, "reset")
        for _ in range(4):
            adb("shell", "input", "swipe", str(cx), str(y_bottom), str(cx), str(y_top), "300")
            adb("shell", "input", "swipe", str(cx), str(y_top), str(cx), str(y_bottom), "300")
        time.sleep(0.5)
        scroll_frames=snapshot_gfx("scroll")
        scroll_count=8
    report = {"schema_version":1,"scenario":"warm unauthenticated login",
              "press":press_frames,"scroll":scroll_frames,
              "press_count":10,"scroll_gesture_count":scroll_count,
              "untraced_press_repeats":untraced,"untraced_press_count_per_repeat":10,
              "renderer_profile":renderer_profile(),
              "scope":"hosted Android emulator, not a physical-device FPS guarantee"}
    (NATIVE/"warm-motion-summary.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
