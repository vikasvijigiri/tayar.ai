"""Synthetic scanner reports exercise the production gate and redaction."""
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
            "appsec": {
                "high": high if high is not None else [],
                "security_score": 43,
                "total_trackers": 432,
                "trackers": 0,
            },
            "manifest_findings": manifest if manifest is not None else [],
        }

    def test_clean_report_is_not_mislabelled_as_432_trackers(self):
        summary = summarize(self.report(), "scanner@digest", "apk-hash")
        self.assertTrue(summary["passed"])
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
        summary = summarize(report, "scanner@digest", "apk-hash")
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
        summary = summarize(report, "scanner@digest", "apk-hash")
        self.assertFalse(summary["passed"])
        self.assertEqual(summary["high_risk_sections"], ["other"])
        self.assertEqual(summary["unrecognized_manifest_high_risk_count"], 1)
        self.assertEqual(summary["unrecognized_high_risk_title_count"], 1)
        self.assertNotIn("SECRET_", json.dumps(summary))

    def test_manifest_only_high_finding_cannot_bypass_gate(self):
        report = self.report(manifest=[{"severity": "high", "rule": "clear_text_traffic"}])
        self.assertFalse(summarize(report, "image", "apk")["passed"])

    def test_malformed_appsec_fails_closed(self):
        for invalid in (None, {}, "bad", [None]):
            with self.subTest(invalid=invalid):
                report = self.report()
                report["appsec"]["high"] = invalid
                with self.assertRaises(ValueError):
                    summarize(report, "image", "apk")
        for invalid in (True, -1, 101, float("nan")):
            with self.subTest(score=invalid):
                report = self.report()
                report["appsec"]["security_score"] = invalid
                with self.assertRaises(ValueError):
                    summarize(report, "image", "apk")

    def test_cli_writes_sanitized_failure_summary_before_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report, apk, output = root / "report.json", root / "app.apk", root / "summary.json"
            report.write_text(json.dumps(self.report(high=[{"section": "certificate", "title": "Debug certificate SECRET_TITLE"}])))
            apk.write_bytes(b"not a real APK; hashing fixture")
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("mobsf_summary.py")), str(report), "scanner@digest", str(apk), str(output)],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(json.loads(output.read_text())["passed"])
            self.assertNotIn("SECRET_TITLE", result.stdout + result.stderr + output.read_text())


if __name__ == "__main__":
    unittest.main()
