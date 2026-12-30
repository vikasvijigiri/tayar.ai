#!/usr/bin/env python3
"""Publish only named, post-auth synthetic emulator screenshots.

This module must never be used by the cloud/production authentication runner.
No raw logs, OTP entry, device dumps, or real learner images are exported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import zlib
from pathlib import Path

SCREENS = ("today", "learn", "course-details", "practice", "answer-result",
           "progress", "revision", "profile", "pro-checkout")
MAGIC = b"\x89PNG\r\n\x1a\n"
MAX_BYTES = 12 * 1024 * 1024
SAFE_CHUNKS = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS"}


def sanitize_png(data: bytes) -> tuple[bytes, int, int]:
    """Keep lossless pixels; strip all metadata and reject malformed PNGs."""
    if not data.startswith(MAGIC) or len(data) > MAX_BYTES:
        raise ValueError("Invalid or excessive PNG")
    output = bytearray(MAGIC)
    at = len(MAGIC)
    width = height = 0
    ended = has_pixels = False
    while at < len(data):
        if at + 12 > len(data):
            raise ValueError("Truncated PNG")
        length = struct.unpack_from(">I", data, at)[0]
        end = at + 12 + length
        if end > len(data):
            raise ValueError("Truncated PNG chunk")
        kind = data[at+4:at+8]
        payload = data[at+8:at+8+length]
        if zlib.crc32(kind + payload) != struct.unpack_from(">I", data, end-4)[0]:
            raise ValueError("Invalid PNG checksum")
        if not width:
            if kind != b"IHDR" or length != 13:
                raise ValueError("Missing PNG header")
            width, height = struct.unpack_from(">II", payload)
            if not 240 <= width <= 4096 or not 320 <= height <= 4096:
                raise ValueError("Unexpected native screenshot dimensions")
        elif kind == b"IHDR":
            raise ValueError("Duplicate PNG header")
        if kind == b"IDAT":
            has_pixels = True
        if kind in SAFE_CHUNKS:
            output.extend(data[at:end])
        elif kind[:1].isupper():
            raise ValueError("Unknown critical PNG chunk")
        at = end
        if kind == b"IEND":
            if length != 0 or at != len(data):
                raise ValueError("Unexpected data after PNG end")
            ended = True
            break
    if not ended or not has_pixels:
        raise ValueError("Incomplete PNG")
    return bytes(output), width, height


def collect(source: Path, destination: Path, profile: dict, env: dict, *, today_diagnostic: bool = False) -> dict:
    if (env.get("APP_ENVIRONMENT") != "qa-device-emulator"
            or env.get("FIREBASE_PROJECT_ID") != "demo-tayar-device"
            or env.get("FIREBASE_AUTH_EMULATOR_HOST") != "127.0.0.1:9099"
            or env.get("FIRESTORE_EMULATOR_HOST") != "127.0.0.1:8080"
            or profile.get("scope") != "local_firebase_emulators_only"
            or profile.get("production_release_acceptance") is not False):
        raise ValueError("Screenshots may only be exported from isolated demo QA")
    if not source.is_dir():
        raise ValueError("Journey screenshot directory missing")
    pending = []
    # A failed later journey may still have a verified Today capture. Its
    # distinct manifest is diagnostic only; never substitute it for full acceptance.
    for screen in (("today",) if today_diagnostic else SCREENS):
        hits = [p for p in source.rglob(screen + ".png")
                if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(source.resolve())]
        if len(hits) != 1:
            raise ValueError("Expected exactly one synthetic screenshot: " + screen)
        content, width, height = sanitize_png(hits[0].read_bytes())
        if profile.get("resolution") != f"{width}x{height}":
            raise ValueError("Screenshot does not match recorded device profile")
        pending.append((screen, content, width, height))
    destination.mkdir(parents=True, exist_ok=False)
    records = []
    for screen, content, width, height in pending:
        (destination / (screen + ".png")).write_bytes(content)
        records.append({"screen": screen, "width": width, "height": height,
                        "sha256": hashlib.sha256(content).hexdigest()})
    return {"schema_version": 1, "scope": ("synthetic_today_diagnostic_only" if today_diagnostic else "synthetic_authenticated_native_screens"),
            "production_release_acceptance": False, "screens": records}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--today-diagnostic", action="store_true", help="Export only the allow-listed Today snapshot for diagnosis; never acceptance")
    args = parser.parse_args()
    profile = json.loads((args.evidence / "device-profile.json").read_text())
    name = "today-diagnostic" if args.today_diagnostic else "visual-screens"
    summary = collect(args.source, args.evidence / name, profile, dict(os.environ), today_diagnostic=args.today_diagnostic)
    (args.evidence / (name + ".json")).write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
