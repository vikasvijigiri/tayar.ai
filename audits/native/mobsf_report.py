"""Bind a report to the exact scanned Android APK before extracting its evidence."""

import re

SHA256 = re.compile(r"[a-fA-F0-9]{64}")
PACKAGE = "ai.tayar.adaptive"


def verified_evidence(report, expected_sha256):
    if not isinstance(report, dict) or report.get("error"):
        raise ValueError("Missing MobSF report")
    if report.get("package_name") != PACKAGE:
        raise ValueError("Unexpected Android package")
    actual = report.get("sha256")
    if (
        not isinstance(expected_sha256, str)
        or not SHA256.fullmatch(expected_sha256)
        or not isinstance(actual, str)
        or not SHA256.fullmatch(actual)
        or actual.lower() != expected_sha256.lower()
    ):
        raise ValueError("MobSF report APK hash mismatch")
    appsec = report.get("appsec")
    manifest = report.get("manifest_analysis")
    if not isinstance(appsec, dict) or not appsec:
        raise ValueError("Missing MobSF appsec")
    if not isinstance(manifest, dict) or not isinstance(manifest.get("manifest_findings"), list):
        raise ValueError("Missing Android manifest analysis")
    # These analysis sections stay on the private runner filesystem;
    # mobsf_summary emits only known rule IDs and aggregate origin counts.
    analysis = {key: report[key] for key in ("code_analysis", "js_analysis") if key in report}
    return {
        **analysis,
        "appsec": appsec,
        "manifest_findings": manifest["manifest_findings"],
        "verified_scan_apk_sha256": actual.lower(),
    }
