"""Synthetic scanner reports exercise the production gate and redaction."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from mobsf_summary import summarize


class MobSFSummaryTests(unittest.TestCase):
    def report(self, high=None, manifest=None):
        return {
            "verified_scan_apk_sha256": "a" * 64,
            "appsec": {
                "high": high if high is not None else [],
                "warning": [], "info": [], "secure": [], "hotspot": [],
                "security_score": 43,
                "total_trackers": 432,
                "trackers": 0,
            },
            "manifest_findings": manifest if manifest is not None else [],
        }

    def test_rule_triage_never_emits_source_paths_or_unknown_ids(self):
        report = self.report()
        report["code_analysis"] = {"findings": {
            "android_insecure_random": {"metadata": {"severity": "warning", "description": "PRIVATE_DESCRIPTION"},
                "files": {"com/google/firebase/auth/PRIVATE_CLASS.java": "PRIVATE_LINE",
                          "ai/tayar/adaptive/PRIVATE_APP.java": "PRIVATE_LINE"}},
            "PRIVATE_UNKNOWN_RULE": {"metadata": {"severity": "warning"}, "files": {"PRIVATE_FILE": 1}},
        }}
        report["js_analysis"] = {"findings": {
            "js_weak_crypto": {"metadata": {"severity": "warning"}, "files": {"assets/index.android.bundle": 1}},
        }}
        result = summarize(report, "image", "a" * 64)
        self.assertEqual(result["code_rule_triage"]["code_analysis"]["findings"], [
            {"rule_id": "android_insecure_random", "severity": "warning",
             "file_origin_counts": {"firebase": 1, "tayar_native": 1}}
        ])
        self.assertEqual(result["code_rule_triage"]["code_analysis"]["unrecognized_findings"], 1)
        self.assertEqual(result["code_rule_triage"]["js_analysis"]["findings"][0]["file_origin_counts"],
                         {"bundled_js_unattributed": 1})
        self.assertNotIn("PRIVATE_", json.dumps(result))

    def test_clean_report_is_not_mislabelled_as_432_trackers(self):
        summary = summarize(self.report(), "scanner@digest", "a" * 64)
        self.assertTrue(summary["passed"])
        self.assertTrue(summary["report_apk_hash_verified"])
        self.assertEqual(summary["scanner_tracker_catalog_size"], 432)
        self.assertEqual(summary["detected_tracker_count"], 0)
        self.assertEqual(summary["high_risk_count"], 0)

    def test_known_high_findings_stay_failed_and_redacted(self):
        report = self.report(
            high=[
                {"section": "certificate", "title": "Debug Certificate",
                 "description": "PRIVATE_SECRET"},
                {"section": "manifest", "title": "App can be installed on a vulnerable unpatched Android version 7.0 [minSdk=24]",
                 "description": "PRIVATE_SECRET"},
            ],
            manifest=[{"severity": "high", "rule": "vulnerable_os_version",
                       "title": "PRIVATE_SECRET"}],
        )
        summary = summarize(report, "scanner@digest", "a" * 64)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["recognized_high_risk_codes"],
                         ["debug_certificate", "vulnerable_min_sdk"])
        self.assertEqual(summary["high_risk_count"], 2)
        self.assertNotIn("PRIVATE_SECRET", json.dumps(summary))

    def test_unknown_high_findings_fail_without_exposing_scanner_strings(self):
        report = self.report(
            high=[{"section": "SECRET_SECTION", "title": "SECRET_TITLE"}],
            manifest=[{"severity": "high", "rule": "SECRET_RULE"}],
        )
        summary = summarize(report, "scanner@digest", "a" * 64)
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["high_risk_sections"], ["other"])
        self.assertEqual(summary["unrecognized_manifest_high_risk_count"], 1)
        self.assertEqual(summary["unrecognized_high_risk_title_count"], 1)
        self.assertNotIn("SECRET_", json.dumps(summary))

    def test_manifest_only_high_finding_cannot_bypass_gate(self):
        report = self.report(manifest=[{"severity": "high", "rule": "clear_text_traffic"}])
        self.assertFalse(summarize(report, "image", "a" * 64)["passed"])

    def test_malformed_appsec_fails_closed(self):
        for invalid in (None, {}, "bad", [None]):
            with self.subTest(invalid=invalid):
                report = self.report()
                report["appsec"]["high"] = invalid
                with self.assertRaises(ValueError):
                    summarize(report, "image", "a" * 64)
        for invalid in (True, -1, 101, float("nan")):
            with self.subTest(score=invalid):
                report = self.report()
                report["appsec"]["security_score"] = invalid
                with self.assertRaises(ValueError):
                    summarize(report, "image", "a" * 64)

    def test_warnings_and_hotspots_are_triaged_without_exposing_private_data(self):
        report = self.report(manifest=[
            {"severity": "warning", "rule": "explicitly_exported", "title": "PRIVATE_CLASS"},
            {"severity": "warning", "rule": "explicitly_exported"},
            {"severity": "warning", "rule": "PRIVATE_RULE"},
        ])
        report["appsec"]["warning"] = [
            {"section": "manifest", "title": "Exported activity PRIVATE_CLASS"},
            {"section": "manifest", "title": "Exported activity PRIVATE_CLASS"},
            {"section": "PRIVATE_SECTION", "title": "PRIVATE_TITLE"},
        ]
        report["appsec"]["hotspot"] = [
            {"section": "secrets", "title": "This app may contain hardcoded secrets",
             "description": "PRIVATE_SECRET"}
        ]
        summary = summarize(report, "image", "a" * 64)
        self.assertTrue(summary["passed"])  # Existing policy gates high risk only.
        self.assertTrue(summary["review_required"])
        self.assertEqual(summary["appsec_finding_counts"]["warning"], 3)
        self.assertEqual(summary["warning_findings"]["by_section"], {"manifest": 2, "other": 1})
        self.assertEqual(summary["warning_findings"]["recognized_title_code_counts"], {"exported_component": 2})
        self.assertEqual(summary["warning_findings"]["unrecognized_title_count"], 1)
        self.assertEqual(summary["hotspot_findings"]["recognized_title_code_counts"], {"possible_hardcoded_secrets": 1})
        self.assertEqual(summary["manifest_warning_codes"], {"exported_component": 2})
        self.assertEqual(summary["unrecognized_manifest_warning_count"], 1)
        self.assertNotIn("PRIVATE_", json.dumps(summary))

    def test_missing_or_malformed_non_high_categories_fail_closed(self):
        for severity in ("warning", "hotspot", "info", "secure"):
            for invalid in (None, False, {}, [False]):
                with self.subTest(severity=severity, invalid=invalid):
                    report = self.report()
                    report["appsec"][severity] = invalid
                    with self.assertRaises(ValueError):
                        summarize(report, "image", "a" * 64)
            report = self.report()
            del report["appsec"][severity]
            with self.assertRaises(ValueError):
                summarize(report, "image", "a" * 64)

    def test_mismatched_or_missing_apk_hash_fails_closed(self):
        report = self.report()
        with self.assertRaises(ValueError):
            summarize(report, "image", "b" * 64)
        del report["verified_scan_apk_sha256"]
        with self.assertRaises(ValueError):
            summarize(report, "image", "a" * 64)

    def test_no_review_when_no_findings(self):
        self.assertFalse(summarize(self.report(), "image", "a" * 64)["review_required"])

    def test_cli_writes_sanitized_failure_summary_before_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report, apk, output = root / "report.json", root / "app.apk", root / "summary.json"
            evidence = self.report(high=[{"section": "certificate", "title": "Debug certificate SECRET_TITLE"}])
            apk.write_bytes(b"not a real APK; hashing fixture")
            evidence["verified_scan_apk_sha256"] = hashlib.sha256(apk.read_bytes()).hexdigest()
            report.write_text(json.dumps(evidence))
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("mobsf_summary.py")), str(report), "scanner@digest", str(apk), str(output)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(json.loads(output.read_text())["passed"])
            self.assertNotIn("SECRET_TITLE", result.stdout + result.stderr + output.read_text())


if __name__ == "__main__":
    unittest.main()
