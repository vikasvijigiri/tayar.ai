"""Report provenance contract tests for the scanner's response."""

import unittest

from mobsf_report import verified_evidence


class MobSFReportTests(unittest.TestCase):
    def report(self):
        return {
            "package_name": "ai.tayar.adaptive",
            "sha256": "a" * 64,
            "appsec": {"high": []},
            "manifest_analysis": {"manifest_findings": []},
            "secrets": ["private scanner findings"],
        }

    def test_accepts_only_fields_needed_for_private_summary(self):
        self.assertEqual(
            verified_evidence(self.report(), "a" * 64),
            {
                "appsec": {"high": []},
                "manifest_findings": [],
                "verified_scan_apk_sha256": "a" * 64,
            }
        )

    def test_sha256_case_is_normalized(self):
        report = self.report()
        report["sha256"] = "A" * 64
        self.assertEqual(
            verified_evidence(report, "a" * 64)["verified_scan_apk_sha256"], "a" * 64
        )

    def test_rejects_missing_wrong_or_malformed_apk_hash(self):
        for value in (None, "b" * 64, "a" * 32, "z" * 64, {}, 123):
            with self.subTest(value=value):
                report = self.report()
                report["sha256"] = value
                with self.assertRaises(ValueError):
                    verified_evidence(report, "a" * 64)
        for expected in (None, "", "a" * 32, "z" * 64, True):
            with self.subTest(expected=expected):
                with self.assertRaises(ValueError):
                    verified_evidence(self.report(), expected)

    def test_rejects_report_errors_wrong_package_and_missing_analysis(self):
        for mutation in (
            lambda report: report.update(error="private information"),
            lambda report: report.update(package_name="other.android"),
            lambda report: report.update(manifest_analysis=None),
            lambda report: report.update(manifest_analysis={"manifest_findings": {}}),
            lambda report: report.update(appsec=[]),
            lambda report: report.pop("appsec"),
        ):
            report = self.report()
            mutation(report)
            with self.assertRaises(ValueError):
                verified_evidence(report, "a" * 64)
        for report in (None, [], 42):
            with self.assertRaises(ValueError):
                verified_evidence(report, "a" * 64)


if __name__ == "__main__":
    unittest.main()
