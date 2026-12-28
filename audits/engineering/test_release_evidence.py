"""Regression tests for the read-only collector; no remote API or secrets."""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "collector", Path(__file__).with_name("collect-release-evidence.py")
)
collector = importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)

SHA = "a" * 40
REPO = "example/tayar"
REF = "main"


class MockGitHub:
    def __init__(self):
        self.run_ids = {kind: i for i, kind in enumerate(collector.WORKFLOWS, 1)}
        self.runs = {}
        self.jobs = {}
        for kind, run_id in self.run_ids.items():
            path, events = collector.WORKFLOWS[kind]
            event = "workflow_dispatch" if kind in {"engineering", "mobile", "rollback", "apk"} else "push"
            assert event in events
            self.runs[run_id] = {
                "id": run_id, "run_attempt": 1, "path": path, "head_sha": SHA,
                "head_branch": REF, "event": event, "status": "completed", "conclusion": "success",
                "repository": {"full_name": REPO}, "head_repository": {"full_name": REPO},
            }
            job_steps = {}
            for requirements in collector.REQUIRED.values():
                for requirement_kind, job, step in requirements:
                    if requirement_kind == kind:
                        job_steps.setdefault(job, []).append({"name": step, "status": "completed", "conclusion": "success"})
            self.jobs[run_id] = {
                "total_count": len(job_steps),
                "jobs": [
                    {
                        "id": 100 + i, "run_id": run_id, "run_attempt": 1, "head_sha": SHA,
                        "name": job, "status": "completed", "conclusion": "success", "steps": steps,
                    }
                    for i, (job, steps) in enumerate(job_steps.items())
                ],
            }

    def get(self, path):
        run_id = int(path.split("/")[3])
        return copy.deepcopy(self.jobs[run_id] if "/attempts/" in path else self.runs[run_id])

    def find_job(self, kind, name):
        return next(job for job in self.jobs[self.run_ids[kind]]["jobs"] if job["name"] == name)


class ReleaseEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.api = MockGitHub()

    def evidence(self):
        return collector.collect(self.api, self.api.run_ids, SHA, REPO, REF)["gates"]

    def test_valid_synthetic_workflow_sources_collect_all_gates(self):
        gates = self.evidence()
        for gate in ("backend", "native", "security", "authenticated_e2e", "visual", "rollback", "production_apk"):
            self.assertEqual(gates[gate]["status"], "passed", gate)
            self.assertTrue(gates[gate]["checks"])
    def test_push_qa_apk_cannot_pass_production_gate(self):
        self.api.runs[self.api.run_ids["apk"]]["event"] = "push"
        self.assertEqual(self.evidence()["production_apk"]["status"], "unverified")

    def test_manual_qa_apk_without_production_acceptance_is_rejected(self):
        job = self.api.find_job("apk", "Verify exact production APK and fresh emulator launch")
        job["conclusion"] = "skipped"
        self.assertEqual(self.evidence()["production_apk"]["status"], "not_run")

    def test_missing_production_verification_step_rejected(self):
        job = self.api.find_job("apk", "Verify exact production APK and fresh emulator launch")
        job["steps"] = [s for s in job["steps"] if s["name"] != "Independently verify artifact provenance, certificate, checksum and manifest"]
        self.assertEqual(self.evidence()["production_apk"]["status"], "unverified")

    def test_wrong_production_apk_revision_rejected(self):
        self.api.runs[self.api.run_ids["apk"]]["head_sha"] = "b" * 40
        self.assertEqual(self.evidence()["production_apk"]["status"], "unverified")

    def test_rollback_run_requires_successful_exact_workflow_step(self):
        job = self.api.find_job("rollback", "Staging rollback rehearsal")
        job["steps"][0]["conclusion"] = "skipped"
        self.assertEqual(self.evidence()["rollback"]["status"], "not_run")

    def test_wrong_rollback_revision_rejected(self):
        self.api.runs[self.api.run_ids["rollback"]]["head_sha"] = "b" * 40
        self.assertEqual(self.evidence()["rollback"]["status"], "unverified")

    def test_untrusted_rollback_trigger_rejected(self):
        self.api.runs[self.api.run_ids["rollback"]]["event"] = "push"
        self.assertEqual(self.evidence()["rollback"]["status"], "unverified")

    def test_opa_requirements_match_collector_contract(self):
        policy = Path(__file__).with_name("policy.rego").read_text(encoding="utf-8")
        policy_checks = json.JSONDecoder().raw_decode(policy.split("required_checks := ", 1)[1])[0]
        expected = {
            gate: sorted([collector.WORKFLOWS[kind][0], job, step] for kind, job, step in checks)
            for gate, checks in collector.REQUIRED.items() if checks
        }
        actual = {gate: sorted(checks) for gate, checks in policy_checks.items()}
        self.assertEqual(actual, expected)
        policy_events = json.JSONDecoder().raw_decode(policy.split("allowed_events := ", 1)[1])[0]
        self.assertEqual(
            {path: set(events) for path, events in policy_events.items()},
            {path: events for path, events in collector.WORKFLOWS.values()},
        )

    def test_scorecard_scope_is_informational(self):
        report = collector.collect(self.api, self.api.run_ids, SHA, REPO, REF)
        self.assertEqual(report["informational"]["scorecard_candidate"]["execution_status"], "unverified")
        self.assertNotIn("scorecard_candidate", report["gates"])
        self.assertEqual(report["gates"]["security"]["status"], "passed")

    def test_wrong_revision_is_unverified(self):
        self.api.runs[self.api.run_ids["mobile"]]["head_sha"] = "b" * 40
        self.assertEqual(self.evidence()["native"]["status"], "unverified")

    def test_other_repository_is_unverified(self):
        self.api.runs[self.api.run_ids["engineering"]]["head_repository"]["full_name"] = "elsewhere/repo"
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_wrong_workflow_path_is_unverified(self):
        self.api.runs[self.api.run_ids["engineering"]]["path"] = ".github/workflows/other.yml"
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_push_only_mobile_run_cannot_pass_auth(self):
        self.api.runs[self.api.run_ids["mobile"]]["event"] = "push"
        self.assertEqual(self.evidence()["authenticated_e2e"]["status"], "unverified")

    def test_push_engineering_cannot_pass_release_coverage(self):
        self.api.runs[self.api.run_ids["engineering"]]["event"] = "push"
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_skipped_release_coverage_cannot_pass(self):
        job = self.api.find_job("engineering", "python")
        next(step for step in job["steps"] if step["name"].startswith("Enforce 90 percent"))["conclusion"] = "skipped"
        self.assertEqual(self.evidence()["backend"]["status"], "not_run")

    def test_missing_release_coverage_cannot_pass(self):
        job = self.api.find_job("engineering", "python")
        job["steps"] = [step for step in job["steps"] if not step["name"].startswith("Enforce 90 percent")]
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_skipped_auth_step_cannot_pass(self):
        job = self.api.find_job("mobile", "Android emulator UI regression")
        next(step for step in job["steps"] if step["name"].startswith("Enforce authenticated"))["conclusion"] = "skipped"
        self.assertEqual(self.evidence()["authenticated_e2e"]["status"], "not_run")

    def test_pixelmatch_smoke_is_not_approved_visual_baseline(self):
        job = self.api.find_job("mobile", "Android emulator UI regression")
        next(step for step in job["steps"] if step["name"].startswith("Enforce approved"))["name"] = "Pixelmatch comparator smoke"
        self.assertEqual(self.evidence()["visual"]["status"], "unverified")

    def test_workflow_failure_overrides_green_required_step(self):
        self.api.runs[self.api.run_ids["engineering"]]["conclusion"] = "failure"
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_failed_job_cannot_pass_green_step(self):
        self.api.find_job("mobile", "MobSF local APK static analysis")["conclusion"] = "failure"
        self.assertEqual(self.evidence()["security"]["status"], "failed")

    def test_missing_signing_evidence_rejected(self):
        job = self.api.find_job("mobile", "Android emulator UI regression")
        job["steps"] = [step for step in job["steps"] if not step["name"].startswith("Sign QA app")]
        self.assertEqual(self.evidence()["native"]["status"], "unverified")

    def test_skipped_apk_upload_rejected(self):
        job = self.api.find_job("mobile", "Android emulator UI regression")
        next(step for step in job["steps"] if step["name"] == "Upload installable Android APK")["conclusion"] = "skipped"
        self.assertEqual(self.evidence()["native"]["status"], "not_run")

    def test_stale_attempt_rejected(self):
        self.api.find_job("engineering", "python")["run_attempt"] = 2
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_truncated_job_response_rejected(self):
        self.api.jobs[self.api.run_ids["engineering"]]["total_count"] += 1
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_duplicate_job_rejected(self):
        source = self.api.jobs[self.api.run_ids["engineering"]]
        source["jobs"].append(copy.deepcopy(self.api.find_job("engineering", "python")))
        source["total_count"] += 1
        self.assertEqual(self.evidence()["backend"]["status"], "unverified")

    def test_duplicate_step_rejected(self):
        job = self.api.find_job("mobile", "Android emulator UI regression")
        step = next(step for step in job["steps"] if step["name"].startswith("Enforce approved"))
        job["steps"].append(copy.deepcopy(step))
        self.assertEqual(self.evidence()["visual"]["status"], "unverified")


class CoverageGateTests(unittest.TestCase):
    def run_gate(self, xml=None):
        script = Path(__file__).with_name("check-release-coverage.py")
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "coverage.xml"
            if xml is not None:
                report.write_text(xml, encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(script), str(report)], capture_output=True, text=True
            )

    def test_at_exact_threshold_passes(self):
        result = self.run_gate('<coverage lines-covered="90" lines-valid="100"/>')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_above_threshold_passes(self):
        result = self.run_gate('<coverage lines-covered="91" lines-valid="100"/>')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_prior_reported_coverage_fails_release(self):
        result = self.run_gate('<coverage lines-covered="1782" lines-valid="2322"/>')
        self.assertEqual(result.returncode, 1)

    def test_rounded_rate_cannot_pass(self):
        result = self.run_gate('<coverage line-rate="0.9" lines-covered="89999" lines-valid="100000"/>')
        self.assertEqual(result.returncode, 1)

    def test_invalid_reports_fail(self):
        for xml in (
            None, "<coverage>", "<not-coverage/>", "<coverage/>",
            '<coverage lines-covered="0" lines-valid="0"/>',
            '<coverage lines-covered="11" lines-valid="10"/>',
            '<coverage lines-covered="-1" lines-valid="10"/>',
        ):
            with self.subTest(xml=xml):
                self.assertEqual(self.run_gate(xml).returncode, 1)


if __name__ == "__main__":
    unittest.main()

