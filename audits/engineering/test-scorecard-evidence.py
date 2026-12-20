import copy
import unittest

from scorecard_evidence import CANDIDATE_CHECKS, REPOSITORY_CHECKS, summarize

REPO = "owner/project"
CANDIDATE = "a" * 40
DEFAULT = "b" * 40


def report(checks=CANDIDATE_CHECKS, revision=CANDIDATE):
    return {
        "repo": {"name": "github.com/" + REPO, "commit": revision},
        "scorecard": {"version": "v5.3.0"},
        "score": 3.2,
        "checks": [
            {"name": name, "score": -1 if name == "Security-Policy" else 0,
             "details": ["not for the sanitized summary"]}
            for name in sorted(checks)
        ],
    }


class ScorecardEvidenceTest(unittest.TestCase):
    def test_repository_scope_reports_distinct_revision(self):
        summary = summarize(report(REPOSITORY_CHECKS, DEFAULT), REPO, CANDIDATE, "repository")
        self.assertFalse(summary["revision_matches_candidate"])
        self.assertEqual(summary["scanned_sha"], DEFAULT)
        self.assertEqual(summary["raw_score"], 3.2)
        self.assertEqual(summary["scope"], "repository_default_branch_and_metadata")

    def test_main_push_requires_exact_full_repository_scan(self):
        with self.assertRaisesRegex(ValueError, "expected commit"):
            summarize(report(REPOSITORY_CHECKS, DEFAULT), REPO, CANDIDATE,
                      "repository", require_exact_revision=True)
        result = summarize(report(REPOSITORY_CHECKS), REPO, CANDIDATE,
                           "repository", require_exact_revision=True)
        self.assertTrue(result["revision_matches_candidate"])
        self.assertEqual(len(result["checks"]), len(REPOSITORY_CHECKS))

    def test_exact_candidate_and_nonassessed_check(self):
        summary = summarize(report(), REPO, CANDIDATE, "candidate")
        self.assertTrue(summary["revision_matches_candidate"])
        self.assertEqual(summary["scope"], "candidate_commit_selected_checks")
        scores = {entry["name"]: entry for entry in summary["checks"]}
        self.assertEqual(scores["Security-Policy"]["assessment"], "not_assessed")
        self.assertEqual(scores["Vulnerabilities"]["score"], 0)
        self.assertEqual(scores["Vulnerabilities"]["assessment"], "below_maximum_score")
        self.assertNotIn("details", scores["Vulnerabilities"])

    def test_wrong_revision_rejected_for_candidate(self):
        with self.assertRaisesRegex(ValueError, "expected commit"):
            summarize(report(revision=DEFAULT), REPO, CANDIDATE, "candidate")

    def test_missing_duplicate_or_unexpected_check_rejected(self):
        for mutation in (
            lambda r: r["checks"].pop(),
            lambda r: r["checks"].append(copy.deepcopy(r["checks"][0])),
            lambda r: r["checks"][0].update(name="Unrecognized"),
        ):
            candidate_report = report()
            mutation(candidate_report)
            with self.assertRaises(ValueError):
                summarize(candidate_report, REPO, CANDIDATE, "candidate")

    def test_invalid_score_and_scanner_rejected(self):
        for score in (True, "10", 11, -2, None):
            candidate_report = report()
            candidate_report["checks"][0]["score"] = score
            with self.assertRaises(ValueError):
                summarize(candidate_report, REPO, CANDIDATE, "candidate")
        candidate_report = report()
        candidate_report["scorecard"]["version"] = "unknown"
        with self.assertRaises(ValueError):
            summarize(candidate_report, REPO, CANDIDATE, "candidate")

    def test_wrong_repository_rejected(self):
        with self.assertRaisesRegex(ValueError, "different repository"):
            summarize(report(), "owner/other", CANDIDATE, "candidate")


if __name__ == "__main__":
    unittest.main()
