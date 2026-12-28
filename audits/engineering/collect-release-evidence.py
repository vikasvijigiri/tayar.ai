#!/usr/bin/env python3
"""Collect exact-revision release gate evidence using read-only GitHub Actions API.

A successful workflow is not a substitute for a successful required job/step.
This producer never accepts caller-supplied gate results or rollback attestations.
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path
from urllib.error import HTTPError, URLError

WORKFLOWS = {
    "engineering": (".github/workflows/engineering-audit.yml", {"workflow_dispatch"}),
    "security": (".github/workflows/security.yml", {"push"}),
    "opengrep": (".github/workflows/opengrep.yml", {"push", "workflow_dispatch"}),
    "mobile": (".github/workflows/mobile-e2e.yml", {"workflow_dispatch"}),
    "rollback": (".github/workflows/release-rollback.yml", {"workflow_dispatch"}),
    "apk": (".github/workflows/android-apk.yml", {"workflow_dispatch"}),
}

# Keep in lockstep with policy.rego. Step names intentionally do not match
# generic workflow success, smoke-only visual checks, or a skipped auth job.
REQUIRED = {
    "backend": [
        ("engineering", "python", "Current Firebase security contract tests"),
        ("engineering", "python", "Full backend tests and coverage"),
        ("engineering", "python", "Enforce 90 percent application line coverage for release"),
        ("engineering", "python", "Ruff baseline"),
    ],
    "native": [
        ("engineering", "component-tests", "Rendered component tests and coverage"),
        ("mobile", "Android emulator UI regression", "Sign QA app and instrumentation APKs with one verified QA key"),
        ("mobile", "Android emulator UI regression", "Upload installable Android APK"),
        ("mobile", "Android emulator UI regression", "Verify final APK least-privilege manifest"),
        ("mobile", "Android emulator UI regression", "Run Maestro flows on hosted Android emulator"),
        ("mobile", "Android emulator UI regression", "Record candidate provenance"),
    ],
    "authenticated_e2e": [
        ("mobile", "Android emulator UI regression", "Enforce authenticated acceptance evidence when requested"),
    ],
    "visual": [
        ("mobile", "Android emulator UI regression", "Enforce approved visual baseline when requested"),
    ],
    "security": [
        ("engineering", "python", "Bandit baseline"),
        ("engineering", "supply-chain (trivy)", "Trivy filesystem"),
        ("engineering", "local-api", "ZAP passive baseline with reviewed cache exception"),
        ("security", "python-audit", "Audit resolved Python development dependencies"),
        ("security", "python-audit", "Audit resolved Python engineering dependencies"),
        ("security", "python-audit", "Audit resolved Python vulnerability scanner dependencies"),
        ("security", "npm-audit", "Audit production JavaScript dependencies"),
        ("security", "Gitleaks repository and change scan", "Scan full reachable candidate history"),
        ("security", "CodeQL static analysis (python)", "Analyze source"),
        ("security", "CodeQL static analysis (javascript-typescript)", "Analyze source"),
        ("opengrep", "audit", "Scan application and generate JSON"),
        ("mobile", "MobSF local APK static analysis", "Scan APK using ephemeral local MobSF"),
    ],
    "production_apk": [
        ("apk", "Verify exact production APK and fresh emulator launch", "Require production signing and exact source revision"),
        ("apk", "Verify exact production APK and fresh emulator launch", "Download exact production build artifact from this workflow run"),
        ("apk", "Verify exact production APK and fresh emulator launch", "Independently verify artifact provenance, certificate, checksum and manifest"),
        ("apk", "Verify exact production APK and fresh emulator launch", "Install, launch and relaunch verified production APK"),
        ("apk", "Verify exact production APK and fresh emulator launch", "Publish exact production candidate smoke evidence"),
    ],
    "rollback": [
        ("rollback", "Staging rollback rehearsal", "Verify previous candidate restored and healthy"),
    ],
}


class EvidenceError(RuntimeError):
    """A failed or unverified evidence source."""


class GitHub:
    def __init__(self, repo, token):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise EvidenceError("Invalid GitHub repository")
        self.base = f"https://api.github.com/repos/{repo}"
        self.headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def get(self, path):
        if not re.fullmatch(r"/actions/runs/[0-9]+(?:/attempts/[0-9]+/jobs\?per_page=100)?", path):
            raise EvidenceError("Unexpected API endpoint")
        request = urllib.request.Request(self.base + path, headers=self.headers)
        # No redirects: keep the Actions read token on the GitHub API origin.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *_args, **_kwargs):
                return None

        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=20) as response:
                return json.load(response)
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            raise EvidenceError(f"GitHub evidence request failed ({type(exc).__name__})") from None


def positive_int(value):
    return type(value) is int and value > 0


def verify_run(api, kind, run_id, sha, repo, ref):
    path, events = WORKFLOWS[kind]
    run = api.get(f"/actions/runs/{run_id}")
    if (
        run.get("id") != run_id
        or run.get("head_sha") != sha
        or run.get("head_branch") != ref
        or run.get("repository", {}).get("full_name") != repo
        or (run.get("head_repository") or {}).get("full_name") != repo
        or run.get("path") != path
        or run.get("event") not in events
        or run.get("status") != "completed"
        or not positive_int(run.get("run_attempt"))
    ):
        raise EvidenceError(f"{kind}: run is not a completed same-revision trusted workflow")

    attempt = run["run_attempt"]
    result = api.get(f"/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
    jobs = result.get("jobs")
    # Avoid ignoring duplicate or missing jobs in truncated API responses.
    if not isinstance(jobs, list) or not jobs or result.get("total_count") != len(jobs):
        raise EvidenceError(f"{kind}: complete job evidence unavailable")
    return run, jobs


def verify_step(source, job_name, step_name, sha, repo, ref):
    run, jobs = source
    result = {
        "workflow": run["path"],
        "run_id": run["id"],
        "run_attempt": run["run_attempt"],
        "run_conclusion": run.get("conclusion"),
        "event": run["event"],
        "candidate_sha": sha,
        "repository": repo,
        "ref": ref,
        "job": job_name,
        "step": step_name,
        "status": "unverified",
    }
    matches = [job for job in jobs if job.get("name") == job_name]
    if len(matches) != 1:
        return result
    job = matches[0]
    if (
        not positive_int(job.get("id"))
        or job.get("run_id") != run["id"]
        or job.get("run_attempt") != run["run_attempt"]
        or job.get("head_sha") != sha
        or job.get("status") != "completed"
    ):
        return result
    result["job_id"] = job["id"]
    if job.get("conclusion") != "success":
        result["status"] = "failed" if job.get("conclusion") == "failure" else "not_run"
        return result
    steps = [step for step in job.get("steps", []) if step.get("name") == step_name]
    if len(steps) == 1 and steps[0].get("status") == "completed":
        result["status"] = {
            "success": "passed",
            "failure": "failed",
            "skipped": "not_run",
        }.get(steps[0].get("conclusion"), "unverified")
    # Green substeps must not turn a failed/cancelled workflow into a release pass.
    if result["status"] == "passed" and run.get("conclusion") != "success":
        result["status"] = "unverified"
    return result


def collect(api, run_ids, sha, repo, ref):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise EvidenceError("Invalid candidate revision")
    if not ref or not re.fullmatch(r"[A-Za-z0-9._/\-]+", ref):
        raise EvidenceError("Invalid candidate branch")
    sources, errors = {}, {}
    for kind in WORKFLOWS:
        try:
            sources[kind] = verify_run(api, kind, run_ids[kind], sha, repo, ref)
        except EvidenceError as exc:
            errors[kind] = str(exc)
    gates = {}
    for name, requirements in REQUIRED.items():
        # Do not mark empty sets as passing.
        if not requirements:
            gates[name] = {"status": "not_run", "checks": [], "reason": "Missing required evidence definition"}
            continue
        checks = []
        for kind, job, step in requirements:
            if kind not in sources:
                checks.append({
                    "workflow": WORKFLOWS[kind][0], "job": job, "step": step,
                    "status": "unverified", "reason": errors[kind],
                })
            else:
                checks.append(verify_step(sources[kind], job, step, sha, repo, ref))
        statuses = {check["status"] for check in checks}
        status = "passed" if statuses == {"passed"} else (
            "failed" if "failed" in statuses else "unverified" if "unverified" in statuses else "not_run"
        )
        gates[name] = {"status": status, "checks": checks}
    # Scorecard measures repository practices and selected candidate checks;
    # its successful execution does not mean all findings are remediated.
    scorecard = {"execution_status": "unverified"}
    if "engineering" in sources:
        scorecard = verify_step(
            sources["engineering"], "supply-chain (scorecard)",
            "Scorecard candidate commit checks", sha, repo, ref,
        )
        scorecard["execution_status"] = scorecard.pop("status")
    scorecard["scope"] = "selected candidate checks; inspect scorecard-candidate-evidence artifact for actual findings"
    return {
        "schema_version": 3,
        "candidate_sha": sha,
        "tested_sha": sha,
        "repository": repo,
        "ref": ref,
        "gates": gates,
        "informational": {"scorecard_candidate": scorecard},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for kind in WORKFLOWS:
        parser.add_argument(f"--{kind}-run", required=True, type=int)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    run_ids = {kind: getattr(args, f"{kind}_run") for kind in WORKFLOWS}
    if not all(positive_int(run_id) for run_id in run_ids.values()):
        parser.error("Workflow run IDs must be positive")
    try:
        repo = os.environ["GITHUB_REPOSITORY"]
        sha = os.environ["GITHUB_SHA"]
        ref = os.environ["GITHUB_REF_NAME"]
        token = os.environ["GITHUB_TOKEN"]
        if not token:
            raise EvidenceError("GITHUB_TOKEN must not be empty")
        evidence = collect(GitHub(repo, token), run_ids, sha, repo, ref)
    except (EvidenceError, KeyError) as exc:
        print(f"Cannot collect evidence: {exc}", file=sys.stderr)
        return 1
    args.output.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    for gate, result in evidence["gates"].items():
        print(f"{gate}: {result['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

