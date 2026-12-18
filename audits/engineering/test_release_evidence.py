"""Regression tests for the read-only collector; no remote API or secrets."""
import copy
import importlib.util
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
            event = "workflow_dispatch" if kind == "mobile" else "push"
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

    def test_valid_automated_sources_never_fabricate_rollback(self):
        gates = self.evidence()
        for gate in ("backend", "native", "security", "authenticated_e2e", "visual"):
            self.assertEqual(gates[gate]["status"], "passed", gate)
            self.assertTrue(gates[gate]["checks"])
        self.assertEqual(gates["rollback"]["status"], "not_run")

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


if __name__ == "__main__":
    unittest.main()
