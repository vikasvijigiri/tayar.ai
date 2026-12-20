"""No-network contract tests for staging rollback operational observations."""
import copy
import importlib.util
import io
import json
import unittest
from pathlib import Path
from typing import ClassVar
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("observe", Path(__file__).with_name("observe-staging-rollback.py"))
observe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observe)

OLD, NEW = "a" * 40, "b" * 40
QA_ID = "tayar-qa-project"
PROD_ID = "tayar-prod-project"


def deploy(i, sha, status="deactivated", trigger="manual"):
    return {
        "id": f"dep-{'0' * 15}{i}", "commit": {"id": sha, "message": "do not emit this"},
        "status": status, "trigger": trigger,
        "createdAt": f"2026-12-19T11:0{i}:00Z", "finishedAt": f"2026-12-19T11:0{i}:30Z",
    }


def service():
    return {
        "id": observe.QA_SERVICE_ID, "name": observe.QA_SERVICE_NAME,
        "repo": observe.QA_REPO, "branch": observe.QA_BRANCH, "rootDir": "backend",
        "type": "web_service", "suspended": "not_suspended", "autoDeploy": "no",
        "autoDeployTrigger": "off", "serviceDetails": {
            "url": observe.QA_ORIGIN, "plan": "free", "healthCheckPath": "/health",
        },
    }


class FakeRender:
    def __init__(self):
        self.meta = service()
        self.rows = [deploy(3, OLD, "live"), deploy(2, NEW), deploy(1, OLD)]
        self.detail_overrides = {}

    def service(self):
        return copy.deepcopy(self.meta)

    def deploys(self):
        return copy.deepcopy(self.rows)

    def deploy(self, deploy_id):
        row = next(row for row in self.rows if row["id"] == deploy_id)
        return copy.deepcopy(self.detail_overrides.get(deploy_id, row))


class FakeQA:
    def __init__(self, revision=OLD, project="", ready=False):
        self.calls = []
        self.responses = {
            "/health/identity": (200, {"environment": "staging", "revision": revision}, "no-store"),
            "/health": (200, {"status": "ok", "service": "tayar-ai-api", "version": "0.1.0"}, "no-store"),
            "/v1/config": (200, {"data_backend": "firestore", "ai_enabled": False,
                                 "firebase_project_id": project}, "public, max-age=300"),
            "/health/ready": (200, {"status": "ready", "dependencies": {"firestore": "connected",
                                                                          "question_bank": "available",
                                                                          "ai_provider_configured": False}}, "no-store")
            if ready else (503, {"detail": {"status": "not_ready", "dependencies": {"firestore": "unavailable"}}}, "no-store"),
        }

    def get(self, path):
        self.calls.append(path)
        return copy.deepcopy(self.responses[path])


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeRender()
        self.qa = FakeQA()

    def report(self):
        return observe.retrospect(self.api, self.qa, OLD, NEW, None)

    def test_actual_source_revision_redeployment_not_native_or_database_restore(self):
        output = self.report()
        self.assertEqual(output["restore_method"], "manual_source_redeployment")
        self.assertTrue(output["source_revision_restored"])
        self.assertFalse(output["provider_native_artifact_rollback"])
        self.assertEqual(output["release_gate"], "not_run")
        self.assertEqual(output["database_restore"], "not_run")
        self.assertEqual(output["authenticated_acceptance"], "not_run")
        self.assertEqual(output["ready_all_three_phases"], "not_verified")
        self.assertEqual(output["http_observations"]["restored"]["readiness_http"], 503)
        self.assertEqual(set(output["http_observations"]), {"restored"})
        self.assertNotIn("do not emit this", json.dumps(output))

    def test_native_provider_rollback_separate(self):
        self.api.rows[0]["trigger"] = "rollback"
        self.api.rows[0]["buildId"] = self.api.rows[2]["buildId"] = "build-old"
        output = self.report()
        self.assertEqual(output["restore_method"], "render_native_artifact_rollback")
        self.assertTrue(output["provider_native_artifact_rollback"])
        self.assertEqual(output["release_gate"], "not_run")

    def test_native_rollback_different_provider_build_denied(self):
        self.api.rows[0]["trigger"] = "rollback"
        self.api.rows[0]["buildId"] = "different"
        self.api.rows[2]["buildId"] = "original"
        with self.assertRaisesRegex(observe.EvidenceError, "build ID"):
            self.report()

    def test_wrong_service_metadata_denied_before_qa_http(self):
        for key, value in (("id", "srv-notqa"), ("branch", "main"), ("autoDeploy", "yes"),
                           ("repo", "https://github.com/elsewhere/tayar"), ("suspended", "suspended")):
            with self.subTest(key=key):
                self.api.meta = service()
                self.api.meta[key] = value
                with self.assertRaisesRegex(observe.EvidenceError, "isolated"):
                    self.report()
        self.assertEqual(self.qa.calls, [])

    def test_wrong_origin_plan_or_readiness_health_path_denied(self):
        for key, value in (("url", "https://tayar-ai-api.onrender.com"), ("plan", "starter"),
                           ("healthCheckPath", "/health/ready")):
            self.api.meta = service()
            self.api.meta["serviceDetails"][key] = value
            with self.assertRaises(observe.EvidenceError):
                self.report()
        self.assertEqual(self.qa.calls, [])

    def test_duplicate_or_unordered_history_denied(self):
        original = self.api.rows[:]
        self.api.rows = [original[0], original[0], original[2]]
        with self.assertRaisesRegex(observe.EvidenceError, "Duplicate"):
            self.report()
        self.api.rows = list(reversed(original))
        with self.assertRaisesRegex(observe.EvidenceError, "newest-first"):
            self.report()

    def test_failed_candidate_cannot_pass(self):
        self.api.rows[1]["status"] = "build_failed"
        with self.assertRaisesRegex(observe.EvidenceError, "deactivated"):
            self.report()

    def test_pending_or_intervening_deploy_cannot_pass(self):
        self.api.rows.insert(0, deploy(4, NEW, "queued"))
        with self.assertRaises(observe.EvidenceError):
            self.report()

    def test_same_or_wrong_revision_rejected(self):
        with self.assertRaisesRegex(observe.EvidenceError, "different commits"):
            observe.retrospect(self.api, self.qa, OLD, OLD, None)
        self.api.rows[1]["commit"]["id"] = "c" * 40
        with self.assertRaisesRegex(observe.EvidenceError, "Newest three"):
            self.report()

    def test_overlapping_deployments_do_not_prove_restore_order(self):
        self.api.rows[1]["finishedAt"] = self.api.rows[0]["finishedAt"]
        with self.assertRaisesRegex(observe.EvidenceError, "Overlapping"):
            self.report()

    def test_detail_conflict_rejected(self):
        detail = copy.deepcopy(self.api.rows[1])
        detail["commit"]["id"] = "c" * 40
        self.api.detail_overrides[detail["id"]] = detail
        with self.assertRaisesRegex(observe.EvidenceError, "disagrees"):
            self.report()

    def test_unrecognized_trigger_does_not_imply_rollback(self):
        self.api.rows[0]["trigger"] = "new_commit"
        with self.assertRaisesRegex(observe.EvidenceError, "Restore was not"):
            self.report()

    def test_identity_mismatch_rejected_prior_to_health(self):
        self.qa = FakeQA(NEW)
        with self.assertRaisesRegex(observe.EvidenceError, "identity"):
            self.report()
        self.assertEqual(self.qa.calls, ["/health/identity"])

    def test_identity_must_be_uncacheable(self):
        self.qa.responses["/health/identity"] = (200, {"environment": "staging", "revision": OLD}, "public")
        with self.assertRaisesRegex(observe.EvidenceError, "no-store"):
            self.report()

    def test_fail_closed_on_firebase_project_no_readiness_request(self):
        self.qa = FakeQA(project=PROD_ID, ready=True)
        with self.assertRaisesRegex(observe.EvidenceError, "Unexpected Firebase project"):
            observe.retrospect(self.api, self.qa, OLD, NEW, QA_ID)
        self.assertNotIn("/health/ready", self.qa.calls)

    def test_ready_without_project_is_invalid(self):
        self.qa = FakeQA(ready=True)
        with self.assertRaisesRegex(observe.EvidenceError, "Unexpected readiness"):
            self.report()

    def test_ready_restored_only_does_not_claim_all_three_phases(self):
        report = observe.retrospect(self.api, FakeQA(project=QA_ID, ready=True), OLD, NEW, QA_ID)
        self.assertEqual(report["http_observations"]["restored"]["readiness_status"], "ready")
        self.assertEqual(report["ready_all_three_phases"], "not_verified")

    def test_identity_rechecked_after_health_and_readiness(self):
        self.report()
        self.assertEqual(self.qa.calls, ["/health/identity", "/health", "/v1/config", "/health/ready", "/health/identity"])

    def test_approved_project_must_be_distinct(self):
        self.assertIsNone(observe.approve_projects(None, None))
        self.assertEqual(observe.approve_projects(QA_ID, PROD_ID), QA_ID)
        for qa, prod in ((QA_ID, QA_ID), (QA_ID, None), (None, PROD_ID), ("a", PROD_ID)):
            with self.assertRaises(observe.EvidenceError):
                observe.approve_projects(qa, prod)

    def test_fresh_provider_history_checked_after_probe(self):
        orig_get = self.qa.get
        def change_revision(path):
            result = orig_get(path)
            if path == "/health/ready":
                self.api.rows.insert(0, deploy(4, NEW, "queued"))
            return result
        self.qa.get = change_revision
        with self.assertRaisesRegex(observe.EvidenceError, "changed"):
            self.report()


class LiveWatchTests(unittest.TestCase):
    def test_live_watch_observes_all_three_phases(self):
        api = FakeRender()
        initial, new, restored = list(reversed(api.rows))
        # Simulate root/operator progressing only when observer has finished prior probes.
        api.rows = [dict(initial, status="live")]
        qa = FakeQA(OLD, QA_ID, ready=True)
        def switch(_api, prior, expected_sha, _deadline, _poll_seconds):
            if expected_sha == NEW:
                api.rows = [dict(new, status="live"), initial]
            else:
                api.rows = [restored, new, initial]
            qa.responses["/health/identity"] = (200, {"environment": "staging", "revision": expected_sha}, "no-store")
            return observe.verified_history(api)[0]
        with patch.object(observe, "wait_successor", switch):
            report = observe.watch(api, qa, OLD, NEW, QA_ID, 120, 5, require_ready=True)
        self.assertEqual(report["observation_mode"], "live_watch")
        self.assertEqual(report["ready_all_three_phases"], "passed")
        self.assertEqual(set(report["http_observations"]), {"baseline", "candidate", "restored"})
        self.assertEqual(report["release_gate"], "not_run")

    def test_release_watch_rejects_unready_baseline_before_any_deploy(self):
        api = FakeRender()
        api.rows = [dict(api.rows[2], status="live")]
        with patch.object(observe, "wait_successor") as successor:
            with self.assertRaisesRegex(observe.EvidenceError, "baseline"):
                observe.watch(api, FakeQA(project=QA_ID), OLD, NEW, QA_ID, 120, 5, require_ready=True)
            successor.assert_not_called()

    def test_release_watch_requires_approved_project(self):
        with self.assertRaisesRegex(observe.EvidenceError, "approved"):
            observe.watch(FakeRender(), FakeQA(), OLD, NEW, None, 120, 5, require_ready=True)

    def test_release_health_check_requires_all_exact_contract_fields(self):
        valid = {"revision": NEW, "identity_http": 200, "liveness_http": 200,
                 "firebase_configured": True, "approved_project_matched": True,
                 "readiness_http": 200, "readiness_status": "ready"}
        observe.require_healthy_phase("candidate", valid, NEW)
        for key, value in (("revision", OLD), ("identity_http", 503),
                           ("liveness_http", 503), ("firebase_configured", False),
                           ("approved_project_matched", False), ("readiness_http", 503),
                           ("readiness_status", "not_ready")):
            with self.subTest(key=key), self.assertRaises(observe.EvidenceError):
                observe.require_healthy_phase("candidate", {**valid, key: value}, NEW)

    def test_wait_successor_rejects_extra_deploy(self):
        api = FakeRender()
        baseline = observe.verified_history(api)[2]
        with self.assertRaisesRegex(observe.EvidenceError, "intervening"):
            observe.wait_successor(api, baseline, NEW, 2, 5, clock=lambda: 0, pause=lambda _: None)

    def test_wait_successor_timeout_is_bounded(self):
        api = FakeRender()
        api.rows = [dict(api.rows[2], status="live")]
        baseline = observe.verified_history(api)[0]
        current = iter((0, 0, 2))
        with self.assertRaisesRegex(observe.EvidenceError, "Timed out"):
            observe.wait_successor(api, baseline, NEW, 1, 5, clock=lambda: next(current), pause=lambda _: None)


class TransportTests(unittest.TestCase):
    def test_no_redirect_handler_refuses_cross_origin_redirect(self):
        self.assertIsNone(observe.NoRedirect().redirect_request(None, None, 302, None, None, "https://other.example/"))

    def test_get_only_with_expected_origin_and_token(self):
        requests = []
        class Response(io.BytesIO):
            headers: ClassVar = {"Content-Type": "application/json", "Cache-Control": "no-store"}
            def getcode(self):
                return 200
        class Opener:
            def open(self, req, timeout):
                requests.append(req)
                return Response(b"{}")
        with patch.object(observe.urllib.request, "build_opener", return_value=Opener()):
            observe.RenderAPI("read-token").service()
            observe.PublicQA().get("/health/identity")
        self.assertEqual(requests[0].full_url, observe.API_ORIGIN + "/services/" + observe.QA_SERVICE_ID)
        self.assertEqual(requests[0].get_header("Authorization"), "Bearer read-token")
        self.assertEqual(requests[1].full_url, observe.QA_ORIGIN + "/health/identity")
        self.assertIsNone(requests[1].get_header("Authorization"))
        self.assertTrue(all(req.get_method() == "GET" for req in requests))

    def test_unapproved_path_or_deploy_id_refused(self):
        with self.assertRaises(observe.EvidenceError):
            observe.PublicQA().get("https://tayar-ai-api.onrender.com/health")
        with self.assertRaises(observe.EvidenceError):
            observe.RenderAPI("read-token").deploy("../rollback")

    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(ValueError):
            observe.no_duplicate_keys([("revision", OLD), ("revision", NEW)])

    def test_list_deploy_wrapper_required(self):
        api = observe.RenderAPI("read-token")
        with patch.object(api, "_get", return_value=[{"deploy": deploy(1, OLD), "cursor": "c"}]):
            self.assertEqual(api.deploys()[0]["commit"]["id"], OLD)
        with patch.object(api, "_get", return_value=[deploy(1, OLD)]), self.assertRaises(observe.EvidenceError):
            api.deploys()


if __name__ == "__main__":
    unittest.main()

