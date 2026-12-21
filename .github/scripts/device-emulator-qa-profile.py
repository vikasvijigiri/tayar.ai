#!/usr/bin/env python3
"""Configure and verify a fixed viewport on a disposable Android QA emulator.

No user-supplied adb parameters, live device, network endpoint or credentials.
Evidence contains display properties only; it is not visual/production approval.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from decimal import Decimal, InvalidOperation
from pathlib import Path

PROFILES = {
    "api35_default": (35, None, None, None),
    "api29_compact": (29, "320x720", 160, Decimal("1.30")),
    "api35_large_font": (35, "480x960", 160, Decimal("1.30")),
}


def adb(*args: str) -> str:
    return subprocess.run(
        ["adb", "shell", *args], check=True, capture_output=True,
        text=True, timeout=30,
    ).stdout.strip()


def effective_value(output: str, kind: str, value_pattern: str) -> str:
    """Require one physical value and at most one override; reject ambiguity."""
    pattern = rf"(Physical|Override) {kind}: ({value_pattern})"
    values = {}
    for line in output.splitlines():
        match = re.fullmatch(pattern, line.strip())
        if not match or match[1] in values:
            raise ValueError("Unexpected emulator display property")
        values[match[1]] = match[2]
    if "Physical" not in values:
        raise ValueError("Missing physical emulator display property")
    return values.get("Override", values["Physical"])


def configure(profile: str, shell=adb) -> dict:
    api, size, density, font = PROFILES[profile]
    if shell("getprop", "ro.kernel.qemu") != "1" and shell("getprop", "ro.boot.qemu") != "1":
        raise ValueError("Responsive QA requires an emulator")
    if shell("getprop", "ro.build.version.sdk") != str(api):
        raise ValueError("Android API level does not match requested profile")

    if size is not None:
        shell("wm", "size", size)
        shell("wm", "density", str(density))
        shell("settings", "put", "system", "font_scale", str(font))

    actual_size = effective_value(shell("wm", "size"), "size", r"[1-9][0-9]*x[1-9][0-9]*")
    actual_density = int(effective_value(shell("wm", "density"), "density", r"[1-9][0-9]*"))
    raw_font = shell("settings", "get", "system", "font_scale")
    if raw_font == "null" and font is None:
        # An unset Android setting is not observed numerical font-scale
        # evidence. Preserve the ordinary device's setting and report null.
        actual_font = None
    else:
        try:
            actual_font = Decimal(raw_font)
        except InvalidOperation as exc:
            raise ValueError("Invalid emulator font scale") from exc
        if not actual_font.is_finite() or not Decimal("0.5") <= actual_font <= Decimal("3.0"):
            raise ValueError("Invalid emulator font scale")
    if size is not None and (actual_size, actual_density, actual_font) != (size, density, font):
        raise ValueError("Emulator did not apply the requested responsive profile")
    return {
        "profile": profile,
        "api": api,
        "resolution": actual_size,
        "density_dpi": actual_density,
        "font_scale": str(actual_font) if actual_font is not None else None,
        "scope": "local_firebase_emulators_only",
        "production_release_acceptance": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=PROFILES)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        record = configure(args.profile)
    except (ValueError, subprocess.SubprocessError, OSError):
        raise SystemExit("Cannot verify emulator display profile") from None
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
