"""Fail closed on MobSF high-risk findings; publish only fixed codes and metrics."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

from mobsf_rule_triage import code_rule_triage

SECTIONS = {
    "certificate", "network", "manifest", "code", "binary", "permissions",
    "secrets", "trackers", "files", "firebase", "domains",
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
    "task_affinity_set": "task_affinity",
    "non_standard_launchmode": "nonstandard_launch_mode",
    "improper_provider_permission": "content_provider_permission",
    "dialer_code_found": "dialer_secret_code",
    "sms_receiver_port_found": "sms_receiver_port",
    "high_intent_priority_found": "high_intent_priority",
    "high_action_priority_found": "high_action_priority",
    "explicitly_exported": "exported_component",
    "exported_intent_filter_exists": "exported_component",
    "exported_protected_permission_normal": "exported_component",
    "exported_protected_permission_dangerous": "exported_component",
    "exported_protected_permission_signatureorsystem": "exported_component",
    "exported_protected_permission_not_defined": "exported_component",
    "exported_protected_permission_normal_app_level": "exported_component",
    "exported_protected_permission_dangerous_app_level": "exported_component",
    "exported_protected_permission": "exported_component",
    "exported_protected_permission_signatureorsystem_app_level": "exported_component",
    "exported_protected_permission_app_level": "exported_component",
    "exported_provider": "exported_component",
    "exported_provider_2": "exported_component",
    "exported_provider_normal": "exported_component",
    "exported_provider_danger": "exported_component",
    "exported_provider_signatureorsystem": "exported_component",
    "exported_provider_unknown": "exported_component",
    "exported_provider_normal_app": "exported_component",
    "exported_provider_danger_appl": "exported_component",
    "exported_provider_signatureorsystem_app": "exported_component",
    "exported_provider_unknown_app": "exported_component",
    "exported_provider_normal_new": "exported_component",
    "exported_provider_danger_new": "exported_component",
    "exported_provider_signatureorsystem_new": "exported_component",
    "exported_provider_unknown_new": "exported_component",
    "exported_provider_normal_app_new": "exported_component",
    "exported_provider_danger_app_new": "exported_component",
    "exported_provider_unknown_app_new": "exported_component",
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
    "hardcoded secrets": "possible_hardcoded_secrets",
    "privacy trackers": "privacy_trackers",
    "critical permission": "dangerous_permissions",
    "certificate/key file": "embedded_certificate_or_key",
    "possible sensitive data": "possible_sensitive_data",
    "insecure random": "insecure_randomness",
    "world readable": "world_readable",
    "world writable": "world_writable",
    "weak hash": "weak_hash",
    "weak encryption": "weak_encryption",
    "logging": "logging_review",
    "webview": "webview_review",
}


SEVERITIES = ("high", "warning", "info", "secure", "hotspot")


def summarize_findings(items):
    sections = Counter()
    code_counts = Counter()
    unmatched = 0
    for item in items:
        section = item.get("section")
        sections[section if isinstance(section, str) and section in SECTIONS else "other"] += 1
        title = item.get("title")
        matched = {
            code for phrase, code in TITLE_CODES.items()
            if isinstance(title, str) and phrase in title.lower()
        }
        code_counts.update(matched)
        unmatched += not matched
    return {
        "count": len(items),
        "by_section": dict(sorted(sections.items())),
        "recognized_title_code_counts": dict(sorted(code_counts.items())),
        "unrecognized_title_count": unmatched,
    }


def summarize(report, image, apk_sha256):
    if report.get("verified_scan_apk_sha256") != apk_sha256:
        raise ValueError("MobSF evidence is not tied to this APK")
    appsec = report.get("appsec")
    if not isinstance(appsec, dict):
        raise ValueError("Missing MobSF appsec object")
    score = appsec.get("security_score")
    if type(score) not in (int, float) or not math.isfinite(score) or not 0 <= score <= 100:
        raise ValueError("MobSF did not return a valid security score")
    for severity in SEVERITIES:
        items = appsec.get(severity)
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise ValueError("Missing or invalid MobSF severity findings field")
    high = appsec["high"]
    summary = {
        "scanner": "MobSF", "image": image, "apk_sha256": apk_sha256,
        "report_apk_hash_verified": True,
        "security_score": score, "high_risk_count": len(high),
        "high_risk_sections": sorted({
            item.get("section") if isinstance(item.get("section"), str)
            and item["section"] in SECTIONS else "other" for item in high
        }),
    }
    # The pinned scanner's score reflects warning as well as high-risk findings.
    # Report counts and locally fixed labels only, never scanner text.
    summary["appsec_finding_counts"] = {severity: len(appsec[severity]) for severity in SEVERITIES}
    summary["code_rule_triage"] = code_rule_triage(report)
    summary["warning_findings"] = summarize_findings(appsec["warning"])
    summary["hotspot_findings"] = summarize_findings(appsec["hotspot"])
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
    manifest_warning_codes = Counter()
    unknown_manifest_warning_count = 0
    manifest_severity_counts = Counter()
    for item in manifest:
        if not isinstance(item, dict):
            raise ValueError("Invalid MobSF manifest finding")
        if item.get("severity") not in ("high", "warning", "info", "secure", "hotspot"):
            raise ValueError("Invalid MobSF manifest severity")
        severity = item["severity"]
        manifest_severity_counts[severity] += 1
        rule = item.get("rule")
        code = MANIFEST_RULE_CODES.get(rule) if isinstance(rule, str) else None
        if severity == "warning":
            if code:
                manifest_warning_codes[code] += 1
            else:
                unknown_manifest_warning_count += 1
        if severity != "high":
            continue
        if code:
            manifest_codes.add(code)
        else:
            unknown_manifest_count += 1

    # Independently count high manifest findings so an inconsistent appsec
    # report cannot pass merely because its high list omitted findings.
    manifest_high_count = sum(
        item.get("severity") == "high" for item in manifest
    )
    summary["manifest_finding_counts"] = {
        severity: manifest_severity_counts[severity] for severity in SEVERITIES
    }
    summary["manifest_warning_codes"] = dict(sorted(manifest_warning_codes.items()))
    summary["unrecognized_manifest_warning_count"] = unknown_manifest_warning_count
    summary["manifest_high_risk_count"] = manifest_high_count
    summary["recognized_manifest_high_risk_codes"] = sorted(manifest_codes)
    summary["recognized_high_risk_codes"] = sorted(codes | manifest_codes)
    summary["unrecognized_high_risk_title_count"] = unknown_title_count
    summary["unrecognized_manifest_high_risk_count"] = unknown_manifest_count
    summary["passed"] = not high and not manifest_high_count
    summary["review_required"] = bool(
        high or manifest_high_count or appsec["warning"] or appsec["hotspot"]
        or manifest_severity_counts["warning"] or manifest_severity_counts["hotspot"]
    )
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
