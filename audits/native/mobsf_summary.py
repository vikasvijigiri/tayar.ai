"""Fail closed on MobSF high-risk findings; publish only fixed codes and metrics."""
import argparse
import hashlib
import json
import math
from pathlib import Path

SECTIONS = {
    "certificate", "network", "manifest", "code", "binary", "permissions",
    "secrets", "trackers", "files", "firebase",
}
# Stable rule IDs emitted by MobSF manifest_analysis.manifest_findings.
# These are fixed public labels; do not print unrecognized scanner strings.
MANIFEST_RULE_CODES = {
    "well_known_assetlinks": "unverified_app_link",
    "clear_text_traffic": "cleartext_traffic",
    "vulnerable_os_version": "vulnerable_min_sdk",
    "vulnerable_os_version2": "vulnerable_min_sdk",
    "app_is_debuggable": "debuggable",
    "app_allowbackup": "allow_backup",
    "allowbackup_not_set": "allow_backup",
    "app_in_test_mode": "test_only",
    "task_hijacking": "task_hijacking",
    "task_hijacking2": "task_hijacking",
}
TITLE_CODES = {
    "debug certificate": "debug_certificate",
    "debuggable": "debuggable",
    "allowbackup": "allow_backup",
    "allow backup": "allow_backup",
    "exported": "exported_component",
    "cleartext": "cleartext_traffic",
    "clear text": "cleartext_traffic",
    "janus": "janus_signature",
    "v1 signature": "v1_signature",
    "task hijacking": "task_hijacking",
    "strandhogg": "task_hijacking",
    "testonly": "test_only",
    "vulnerable unpatched android version": "vulnerable_min_sdk",
    "assetlinks.json file not found": "unverified_app_link",
}


def summarize(report, image, apk_sha256):
    appsec = report.get("appsec")
    if not isinstance(appsec, dict):
        raise ValueError("Missing MobSF appsec object")
    score = appsec.get("security_score")
    if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 100:
        raise ValueError("MobSF did not return a valid security score")
    high = appsec.get("high")
    if not isinstance(high, list) or any(not isinstance(item, dict) for item in high):
        raise ValueError("Missing or invalid MobSF high-risk findings field")
    summary = {
        "scanner": "MobSF", "image": image, "apk_sha256": apk_sha256,
        "security_score": score, "high_risk_count": len(high),
        "high_risk_sections": sorted({
            item.get("section") if isinstance(item.get("section"), str)
            and item["section"] in SECTIONS else "other" for item in high
        }),
    }
    # MobSF total_trackers counts the scanner's catalog, not the APK's
    # detections. Keep the two quantities distinct.
    for raw, label in (
        ("total_trackers", "scanner_tracker_catalog_size"),
        ("trackers", "detected_tracker_count"),
    ):
        value = appsec.get(raw)
        if type(value) is int and value >= 0:
            summary[label] = value

    codes = set()
    unknown_title_count = 0
    for item in high:
        title = item.get("title")
        matched = {
            code for phrase, code in TITLE_CODES.items()
            if isinstance(title, str) and phrase in title.lower()
        }
        codes.update(matched)
        if not matched:
            unknown_title_count += 1

    manifest = report.get("manifest_findings")
    if not isinstance(manifest, list):
        raise ValueError("Invalid MobSF manifest findings")
    manifest_codes = set()
    unknown_manifest_count = 0
    for item in manifest:
        if not isinstance(item, dict):
            raise ValueError("Invalid MobSF manifest finding")
        if item.get("severity") not in ("high", "warning", "info", "secure", "hotspot"):
            raise ValueError("Invalid MobSF manifest severity")
        if item["severity"] != "high":
            continue
        rule = item.get("rule")
        code = MANIFEST_RULE_CODES.get(rule) if isinstance(rule, str) else None
        if code:
            manifest_codes.add(code)
        else:
            unknown_manifest_count += 1

    # Independently count high manifest findings so an inconsistent appsec
    # report cannot pass merely because its high list omitted findings.
    manifest_high_count = sum(
        item.get("severity") == "high" for item in manifest
    )
    summary["manifest_high_risk_count"] = manifest_high_count
    summary["recognized_manifest_high_risk_codes"] = sorted(manifest_codes)
    summary["recognized_high_risk_codes"] = sorted(codes | manifest_codes)
    summary["unrecognized_high_risk_title_count"] = unknown_title_count
    summary["unrecognized_manifest_high_risk_count"] = unknown_manifest_count
    summary["passed"] = not high and not manifest_high_count
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    parser.add_argument("image")
    parser.add_argument("apk", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text())
        if not isinstance(report, dict):
            raise ValueError("Invalid MobSF report object")
        with args.apk.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        summary = summarize(report, args.image, digest)
    except (OSError, ValueError):
        # Never echo arbitrary scanner content (including malformed JSON).
        raise SystemExit("Invalid MobSF report or APK; scan cannot pass") from None
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))
    if not summary["passed"]:
        raise SystemExit("MobSF high-risk findings require review; not release-approved")


if __name__ == "__main__":
    main()
