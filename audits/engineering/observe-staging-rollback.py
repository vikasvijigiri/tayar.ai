"""Read-only observation of exact-revision Rollback on the isolated Tayar QA service.

The operator performs deployments separately. This program cannot deploy or
roll back anything; it only reads the Render API and public staging endpoints.
Its report is operational evidence, NOT an authorization/OPA pass.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path

API_ORIGIN = "https://api.render.com/v1"
QA_ORIGIN = "https://tayar-ai-qa.onrender.com"
QA_SERVICE_ID = "srv-dcj6upuc6qcc73agu1hg"
QA_SERVICE_NAME = "tayar-ai-qa"
QA_BRANCH = "qa/staging-candidate"
QA_REPO = "https://github.com/vikasvijigiri/tayar.ai"
SHA_RE = re.compile(r"[0-9a-f]{40}")
DEPLOY_RE = re.compile(r"dep-[a-z0-9]{10,64}")
PROJECT_RE = re.compile(r"[a-z][a-z0-9-]{4,29}")
MAX_RESPONSE_BYTES = 1_000_000
IN_PROGRESS = {"created", "queued", "build_in_progress", "update_in_progress", "pre_deploy_in_progress"}
SOURCE_TRIGGERS = {"manual", "api"}


class EvidenceError(RuntimeError):
    """Missing, conflicting, unexpected, or unsafe observed evidence."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def no_duplicate_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def read_json(origin, path, headers, opener=None):
    """Fixed-origin TLS GET only; never send an API token to the application."""
    request = urllib.request.Request(
        origin + path, headers={"Accept": "application/json", "Cache-Control": "no-cache", **headers}, method="GET"
    )
    # HTTPError includes a response body; only 503 on the readiness probe is data.
    try:
        response = (opener or urllib.request.build_opener(NoRedirect())).open(request, timeout=25)
    except urllib.error.HTTPError as exc:
        if origin == QA_ORIGIN and path == "/health/ready" and exc.code == 503:
            response = exc
        else:
            exc.close()
            raise EvidenceError(f"{path}: HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise EvidenceError(f"{path}: network request failed") from None
    with response:
        try:
            status = response.getcode()
            content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                raise ValueError("non-JSON response")
            body = response.read(MAX_RESPONSE_BYTES + 1)
            if len(body) > MAX_RESPONSE_BYTES:
                raise ValueError("response too large")
            parsed = json.loads(body, object_pairs_hook=no_duplicate_keys)
        except (ValueError, UnicodeError, OSError):
            raise EvidenceError(f"{path}: invalid or oversized JSON") from None
        return status, parsed, response.headers.get("Cache-Control", "")


class RenderAPI:
    def __init__(self, token):
        if not isinstance(token, str) or not token or any(c in token for c in "\r\n"):
            raise EvidenceError("A dedicated read-only Render token is required")
        self.headers = {"Authorization": "Bearer " + token}

    def _get(self, path):
        status, value, _ = read_json(API_ORIGIN, path, self.headers)
        if status != 200:
            raise EvidenceError("Render API request did not return 200")
        return value

    def service(self):
        return self._get(f"/services/{QA_SERVICE_ID}")

    def deploys(self):
        data = self._get(f"/services/{QA_SERVICE_ID}/deploys?limit=20")
        # The Render OpenAPI deployList is an array of {deploy, cursor} objects.
        if not isinstance(data, list) or not 1 <= len(data) <= 20:
            raise EvidenceError("Invalid or empty Render deploy list")
        if any(not isinstance(item, dict) or not isinstance(item.get("deploy"), dict) for item in data):
            raise EvidenceError("Invalid Render deploy list record")
        return [item["deploy"] for item in data]

    def deploy(self, deploy_id):
        if not isinstance(deploy_id, str) or DEPLOY_RE.fullmatch(deploy_id) is None:
            raise EvidenceError("Invalid Render deploy ID")
        return self._get(f"/services/{QA_SERVICE_ID}/deploys/{deploy_id}")


class PublicQA:
    def get(self, path):
        if path not in {"/health/identity", "/health", "/v1/config", "/health/ready"}:
            raise EvidenceError("Unexpected QA endpoint")
        return read_json(QA_ORIGIN, path, {})


def require_sha(sha):
    if not isinstance(sha, str) or SHA_RE.fullmatch(sha) is None:
        raise EvidenceError("Commit revisions must be immutable lowercase 40-character SHAs")
    return sha


def approve_projects(qa, production):
    if not qa and not production:
        return None
    if (
        not isinstance(qa, str) or not isinstance(production, str)
        or PROJECT_RE.fullmatch(qa) is None or PROJECT_RE.fullmatch(production) is None
        or qa == production
    ):
        raise EvidenceError("Both independently approved, distinct Firebase project IDs are required")
    return qa


def timestamp(value):
    if not isinstance(value, str):
        raise EvidenceError("Missing Render deployment timestamp")
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            raise ValueError("missing timezone")
        return parsed.astimezone(UTC)
    except ValueError:
        raise EvidenceError("Invalid Render deployment timestamp") from None


def verify_service(record):
    if not isinstance(record, dict) or not isinstance(record.get("serviceDetails"), dict):
        raise EvidenceError("Invalid Render service metadata")
    required = {
        "id": QA_SERVICE_ID, "name": QA_SERVICE_NAME, "repo": QA_REPO,
        "branch": QA_BRANCH, "rootDir": "backend", "type": "web_service",
        "suspended": "not_suspended", "autoDeploy": "no",
    }
    details = record["serviceDetails"]
    if (
        any(record.get(key) != value for key, value in required.items())
        or record.get("autoDeployTrigger") not in (None, "off")
        or details.get("url") != QA_ORIGIN or details.get("plan") != "free"
        or details.get("healthCheckPath") != "/health"
    ):
        raise EvidenceError("Render metadata is not the expected isolated free manual-deploy QA service")
    return {**required, "url": QA_ORIGIN, "plan": "free", "health_check": "/health"}


def verify_record(row):
    if not isinstance(row, dict) or not isinstance(row.get("commit"), dict):
        raise EvidenceError("Missing Git commit on Render deployment")
    deploy_id = row.get("id")
    if not isinstance(deploy_id, str) or DEPLOY_RE.fullmatch(deploy_id) is None:
        raise EvidenceError("Invalid Render deploy ID")
    revision = require_sha(row["commit"].get("id"))
    created = timestamp(row.get("createdAt"))
    result = {"id": deploy_id, "sha": revision, "status": row.get("status"),
              "trigger": row.get("trigger"), "created_at": created.isoformat()}
    if row.get("finishedAt") is not None:
        finished = timestamp(row["finishedAt"])
        if created > finished:
            raise EvidenceError("Deploy finished before creation")
        result["finished_at"] = finished.isoformat()
    if row.get("buildId") is not None:
        if not isinstance(row["buildId"], str) or not row["buildId"]:
            raise EvidenceError("Invalid provider build ID")
        result["build_id"] = row["buildId"]
    return result


def verified_history(api):
    records = [verify_record(row) for row in api.deploys()]
    if len({row["id"] for row in records}) != len(records):
        raise EvidenceError("Duplicate Render deploy list IDs")
    if any(timestamp(new["created_at"]) <= timestamp(old["created_at"]) for new, old in pairwise(records)):
        raise EvidenceError("Render deploy list not in strict newest-first order")
    return records


def match_retrieve(api, record):
    if verify_record(api.deploy(record["id"])) != record:
        raise EvidenceError("Render deploy detail disagrees with Render deploy history")


def classify_restore(baseline, restored):
    if restored["trigger"] == "rollback":
        if baseline.get("build_id") and restored.get("build_id") and baseline["build_id"] != restored["build_id"]:
            raise EvidenceError("Native rollback provider build ID differs from baseline")
        return "render_native_artifact_rollback"
    if restored["trigger"] in SOURCE_TRIGGERS:
        return "manual_source_redeployment"
    raise EvidenceError("Restore was not a manual/API source deploy or explicit Render rollback")


def validate_sequence(api, history, previous_sha, candidate_sha, baseline_deploy=None):
    require_sha(previous_sha)
    require_sha(candidate_sha)
    if previous_sha == candidate_sha:
        raise EvidenceError("Baseline and candidate must be different commits")
    if len(history) < 3:
        raise EvidenceError("At least three consecutive Render deployments are required")
    restored, candidate, baseline = history[:3]
    if baseline_deploy is not None and baseline["id"] != baseline_deploy:
        raise EvidenceError("Baseline deploy differs from the recorded starting deploy")
    if [baseline["sha"], candidate["sha"], restored["sha"]] != [previous_sha, candidate_sha, previous_sha]:
        raise EvidenceError("Newest three Render deploys do not match baseline → candidate → baseline")
    if [baseline["status"], candidate["status"], restored["status"]] != ["deactivated", "deactivated", "live"]:
        raise EvidenceError("Previous deployments must be deactivated and restored deployment live")
    if candidate["trigger"] not in SOURCE_TRIGGERS:
        raise EvidenceError("Candidate deploy must be explicit manual/API source deployment")
    for record in (baseline, candidate, restored):
        if not record.get("finished_at"):
            raise EvidenceError("Successful deploy lacks completion time")
        match_retrieve(api, record)
    for first, second in ((baseline, candidate), (candidate, restored)):
        if timestamp(first["finished_at"]) > timestamp(second["created_at"]):
            raise EvidenceError("Overlapping deployments cannot demonstrate ordered restoration")
    return baseline, candidate, restored, classify_restore(baseline, restored)


def probe_live(qa, sha, approved_project):
    """Probe identity first and last. Never call readiness for an unapproved DB."""
    identity = {"environment": "staging", "revision": require_sha(sha)}

    def check_identity():
        code, value, cache = qa.get("/health/identity")
        if code != 200 or value != identity or "no-store" not in {part.strip().lower() for part in cache.split(",")}:
            raise EvidenceError("Staging HTTP identity/revision or no-store contract did not match")

    check_identity()
    code, value, _ = qa.get("/health")
    if (
        code != 200 or not isinstance(value, dict) or value.get("status") != "ok"
        or value.get("service") != "tayar-ai-api" or not isinstance(value.get("version"), str)
        or not value["version"]
    ):
        raise EvidenceError("Staging public liveness contract did not pass")
    config_code, config, _ = qa.get("/v1/config")
    if (
        config_code != 200 or not isinstance(config, dict)
        or config.get("data_backend") != "firestore" or config.get("ai_enabled") is not False
        or not isinstance(config.get("firebase_project_id"), str)
    ):
        raise EvidenceError("Staging Firestore-only, AI-disabled config could not be verified")
    configured = config["firebase_project_id"]
    if configured and configured != approved_project:
        raise EvidenceError("Unexpected Firebase project; readiness request refused")
    ready_code, ready, _ = qa.get("/health/ready")
    dependencies = ready.get("dependencies") if isinstance(ready, dict) else None
    ready_shape = (
        ready_code == 200 and isinstance(ready, dict) and ready.get("status") == "ready"
        and isinstance(dependencies, dict) and dependencies.get("firestore") == "connected"
        and dependencies.get("question_bank") == "available"
        and dependencies.get("ai_provider_configured") is False
    )
    if ready_code not in (200, 503) or (ready_code == 200 and (not configured or not ready_shape)):
        raise EvidenceError("Unexpected readiness response; no valid isolated ready state")
    check_identity()
    return {
        "revision": sha, "identity_http": 200, "liveness_http": 200,
        "api_version": value["version"], "firebase_configured": bool(configured),
        "approved_project_matched": bool(configured and configured == approved_project),
        "readiness_http": ready_code,
        "readiness_status": "ready" if ready_shape else "not_ready",
        "observed_at": datetime.now(UTC).isoformat(),
    }


def observe_live(api, qa, record, approved_project):
    match_retrieve(api, record)
    if record["status"] != "live" or not record.get("finished_at"):
        raise EvidenceError("Cannot probe a non-live Render deployment")
    observation = probe_live(qa, record["sha"], approved_project)
    verify_service(api.service())
    if verified_history(api)[0] != record:
        raise EvidenceError("Deployment changed while HTTP identity/readiness were observed")
    match_retrieve(api, record)
    return observation


def make_report(service, records, restore_method, observations, mode):
    readiness = "passed" if all(
        observations.get(phase, {}).get("readiness_status") == "ready"
        for phase in ("baseline", "candidate", "restored")
    ) else "not_verified"
    return {
        "schema_version": 1,
        "scope": "isolated_staging_operational_observation_only",
        "observation_mode": mode,
        "service": service,
        "deployments": dict(zip(("baseline", "candidate", "restored"), records)),
        "restore_method": restore_method,
        "source_revision_restored": True,
        "provider_native_artifact_rollback": restore_method == "render_native_artifact_rollback",
        "http_observations": observations,
        "ready_all_three_phases": readiness,
        "authenticated_acceptance": "not_run",
        "database_restore": "not_run",
        "release_gate": "not_run",
        "release_gate_reason": "Operational report, not an independently protected exact-revision workflow producer",
        "observed_at": datetime.now(UTC).isoformat(),
    }


def retrospect(api, qa, previous_sha, candidate_sha, approved_project):
    service = verify_service(api.service())
    history = verified_history(api)
    baseline, candidate, restored, method = validate_sequence(api, history, previous_sha, candidate_sha)
    observation = observe_live(api, qa, restored, approved_project)
    return make_report(service, (baseline, candidate, restored), method, {"restored": observation}, "retrospective")


def wait_successor(api, earlier, expected_sha, deadline, poll_seconds, clock=time.monotonic, pause=time.sleep):
    """Watch one next deployment; reject intervening/failed deployments rather than skipping."""
    while clock() < deadline:
        verify_service(api.service())
        history = verified_history(api)
        matches = [i for i, record in enumerate(history) if record["id"] == earlier["id"]]
        if len(matches) != 1 or matches[0] > 1:
            raise EvidenceError("Unexpected intervening deployment or missing prior deployment")
        if matches[0] == 1:
            record = history[0]
            if record["sha"] != expected_sha:
                raise EvidenceError("Unexpected successor revision")
            if record["status"] == "live":
                return record
            if record["status"] not in IN_PROGRESS:
                raise EvidenceError("Successor deployment failed, canceled, or was deactivated")
        pause(min(poll_seconds, max(0, deadline - clock())))
    raise EvidenceError("Timed out waiting for independently triggered staging deployment")


def require_healthy_phase(phase, observation, sha):
    if (
        observation.get("revision") != sha
        or observation.get("identity_http") != 200
        or observation.get("liveness_http") != 200
        or observation.get("firebase_configured") is not True
        or observation.get("approved_project_matched") is not True
        or observation.get("readiness_http") != 200
        or observation.get("readiness_status") != "ready"
    ):
        raise EvidenceError(f"Release rollback requires a healthy isolated {phase} revision")


def watch(api, qa, previous_sha, candidate_sha, approved_project, timeout_seconds, poll_seconds, *, require_ready=False):
    if require_ready and not approved_project:
        raise EvidenceError("Release rollback requires an independently approved QA project")

    require_sha(previous_sha)
    require_sha(candidate_sha)
    if previous_sha == candidate_sha:
        raise EvidenceError("Baseline and candidate must be different commits")
    service = verify_service(api.service())
    initial = verified_history(api)[0]
    if initial["sha"] != previous_sha:
        raise EvidenceError("Start with the baseline revision already live")
    observation = {"baseline": observe_live(api, qa, initial, approved_project)}
    if require_ready:
        require_healthy_phase("baseline", observation["baseline"], previous_sha)
    print("Verified live baseline; operator may now deploy the exact candidate to QA.", file=sys.stderr, flush=True)
    deadline = time.monotonic() + timeout_seconds
    candidate = wait_successor(api, initial, candidate_sha, deadline, poll_seconds)
    if candidate["trigger"] not in SOURCE_TRIGGERS:
        raise EvidenceError("Candidate deploy must be explicit manual/API source deployment")
    observation["candidate"] = observe_live(api, qa, candidate, approved_project)
    print("Verified live candidate; operator may now restore the baseline on QA.", file=sys.stderr, flush=True)
    restored = wait_successor(api, candidate, previous_sha, deadline, poll_seconds)
    baseline, checked_candidate, checked_restored, method = validate_sequence(
        api, verified_history(api), previous_sha, candidate_sha, baseline_deploy=initial["id"]
    )
    if checked_candidate["id"] != candidate["id"] or checked_restored["id"] != restored["id"]:
        raise EvidenceError("Final provider history differs from observed deployment sequence")
    observation["restored"] = observe_live(api, qa, checked_restored, approved_project)
    if require_ready:
        for phase, sha in (("baseline", previous_sha), ("candidate", candidate_sha), ("restored", previous_sha)):
            require_healthy_phase(phase, observation[phase], sha)
    return make_report(service, (baseline, checked_candidate, checked_restored), method, observation, "live_watch")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-sha", required=True)
    parser.add_argument("--candidate-sha", required=True)
    parser.add_argument("--mode", choices=("retrospective", "live-watch"), default="retrospective")
    parser.add_argument("--timeout-seconds", type=int, default=1200)
    parser.add_argument("--poll-seconds", type=int, default=10)
    parser.add_argument("--require-ready", action="store_true",
                        help="Require live observation of three healthy isolated revisions")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    if not 30 <= args.timeout_seconds <= 1800 or not 5 <= args.poll_seconds <= 60:
        parser.error("Watch timeout must be 30–1800 seconds; poll interval 5–60 seconds")
    if args.require_ready and args.mode != "live-watch":
        parser.error("Release readiness requires live-watch, never retrospective history")
    if args.output.exists():
        parser.error("Choose a new output path; refusing to overwrite evidence")
    try:
        require_sha(args.previous_sha)
        require_sha(args.candidate_sha)
        approved = approve_projects(os.environ.get("QA_FIREBASE_PROJECT_ID"), os.environ.get("PROD_FIREBASE_PROJECT_ID"))
        api = RenderAPI(os.environ.get("RENDER_STAGING_READ_TOKEN"))
        qa = PublicQA()
        if args.mode == "live-watch":
            report = watch(api, qa, args.previous_sha, args.candidate_sha, approved,
                           args.timeout_seconds, args.poll_seconds, require_ready=args.require_ready)
        else:
            report = retrospect(api, qa, args.previous_sha, args.candidate_sha, approved)
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
    except (EvidenceError, OSError) as exc:
        print(f"Cannot verify staging rollback observation: {exc}", file=sys.stderr)
        return 1
    print(f"Verified {report['restore_method']} (source revision and live HTTP identity restored).")
    print(f"Readiness across all phases: {report['ready_all_three_phases']}; production release gate remains not_run.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

