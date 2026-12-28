package tayar.release
import rego.v1

# Synthetic unit-test data only; not release evidence.
sha := "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
repo := "example/tayar"
fixture_runs := {
  ".github/workflows/engineering-audit.yml": 101,
  ".github/workflows/security.yml": 102,
  ".github/workflows/opengrep.yml": 103,
  ".github/workflows/mobile-e2e.yml": 104,
  ".github/workflows/release-rollback.yml": 105,
  ".github/workflows/android-apk.yml": 106,
}
fixture_check(requirement) := {
  "workflow": requirement[0], "job": requirement[1], "step": requirement[2],
  "status": "passed", "run_conclusion": "success",
  "run_id": fixture_runs[requirement[0]],
  "run_attempt": 1, "job_id": 100,
  "candidate_sha": sha, "repository": repo, "ref": "main",
  "event": fixture_event(requirement[0]),
}

fixture_event(workflow) := "workflow_dispatch" if {
  workflow in [".github/workflows/engineering-audit.yml", ".github/workflows/mobile-e2e.yml", ".github/workflows/release-rollback.yml", ".github/workflows/android-apk.yml"]
} else := "push"

fixture := {
  "schema_version": 3,
  "candidate_sha": sha,
  "tested_sha": sha,
  "repository": repo,
  "ref": "main",
  "gates": {name: {"status": "passed", "checks": [fixture_check(requirement) | some requirement in required_checks[name]]} | some name in object.keys(required_checks)},
}

test_complete_evidence_allowed if {
  allow with input as fixture
}
test_missing_evidence_denied if {
  # object.union recursively merges objects, so use an actual replacement.
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates", "value": {}}])
  not allow with input as candidate
}
test_missing_single_gate_denied if {
  candidate := json.patch(fixture, [{"op": "remove", "path": "/gates/backend"}])
  not allow with input as candidate
}
test_legacy_passed_strings_denied if {
  not allow with input as {"candidate_sha":sha,"tested_sha":sha,"gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"passed","security":"passed","rollback":"passed"}}
}
test_wrong_revision_denied if {
  not allow with input as object.union(fixture, {"tested_sha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"})
}
test_not_main_denied if {
  not allow with input as object.union(fixture, {"ref": "feature/example"})
}
test_unverified_rollback_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/rollback", "value": {"status":"not_run","checks":[]}}])
  not allow with input as candidate
}
test_skipped_auth_step_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/authenticated_e2e/checks/0/status", "value": "not_run"}])
  not allow with input as candidate
}
test_push_auth_step_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/authenticated_e2e/checks/0/event", "value": "push"}])
  not allow with input as candidate
}
test_visual_smoke_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/visual/checks/0/step", "value": "Pixelmatch comparator smoke"}])
  not allow with input as candidate
}
test_failed_workflow_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/security/checks/0/run_conclusion", "value": "failure"}])
  not allow with input as candidate
}
test_other_repository_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/native/checks/0/repository", "value": "other/repo"}])
  not allow with input as candidate
}
test_conflicting_attempt_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/native/checks/1/run_attempt", "value": 2}])
  not allow with input as candidate
}
test_wrong_step_revision_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/visual/checks/0/candidate_sha", "value": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}])
  not allow with input as candidate
}


test_missing_or_skipped_release_coverage_denied if {
  checks := [check | some check in fixture.gates.backend.checks; check.step != "Enforce 90 percent application line coverage for release"]
  candidate := json.patch(fixture, [{"op":"replace","path":"/gates/backend/checks","value":checks}])
  not allow with input as candidate
  skipped := [object.union(check, {"status": "not_run"}) | some check in fixture.gates.backend.checks; check.step == "Enforce 90 percent application line coverage for release"]
  combined := array.concat(checks, skipped)
  candidate_skipped := json.patch(fixture, [{"op":"replace","path":"/gates/backend/checks","value":combined}])
  not allow with input as candidate_skipped
}

test_push_engineering_evidence_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/backend/checks/0/event", "value": "push"}])
  not allow with input as candidate
}

test_missing_signing_or_upload_denied if {
  every step in ["Sign QA app and instrumentation APKs with one verified QA key", "Upload installable Android APK"] {
    checks := [check | some check in fixture.gates.native.checks; check.step != step]
    candidate := json.patch(fixture, [{"op":"replace","path":"/gates/native/checks","value":checks}])
    not allow with input as candidate
  }
}

test_legacy_v2_evidence_denied if {
  not allow with input as object.union(fixture, {"schema_version": 2})
}

test_missing_production_apk_denied if {
  candidate := json.patch(fixture, [{"op": "remove", "path": "/gates/production_apk"}])
  not allow with input as candidate
}

test_push_qa_apk_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/production_apk/checks/0/event", "value": "push"}])
  not allow with input as candidate
}

test_skipped_production_apk_denied if {
  candidate := json.patch(fixture, [{"op": "replace", "path": "/gates/production_apk/checks/0/status", "value": "not_run"}])
  not allow with input as candidate
}
