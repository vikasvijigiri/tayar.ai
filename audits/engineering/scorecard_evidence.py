"""Validate and summarize Scorecard evidence without confusing repository and candidate scores."""

import argparse
import json
import math
import re
from pathlib import Path

CANDIDATE_CHECKS = frozenset({
    "Dangerous-Workflow", "Pinned-Dependencies", "Security-Policy", "Vulnerabilities",
})
REPOSITORY_CHECKS = CANDIDATE_CHECKS | frozenset({
    "Binary-Artifacts", "Branch-Protection", "CI-Tests", "CII-Best-Practices",
    "Code-Review", "Contributors", "Dependency-Update-Tool", "Fuzzing",
    "License", "Maintained", "Packaging", "SAST", "Signed-Releases",
    "Token-Permissions",
})
SHA = re.compile(r"[0-9a-f]{40}")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def summarize(report, repository, candidate_sha, scope, require_exact_revision=False):
    if not REPOSITORY.fullmatch(repository) or not SHA.fullmatch(candidate_sha):
        raise ValueError("Invalid expected repository or candidate commit")
    if scope not in {"repository", "candidate"}:
        raise ValueError("Invalid Scorecard evidence scope")
    if not isinstance(report, dict):
        raise ValueError("Scorecard report must be an object")
    repo = report.get("repo")
    if not isinstance(repo, dict) or repo.get("name") != f"github.com/{repository}":
        raise ValueError("Scorecard report is for a different repository")
    scanned_sha = repo.get("commit")
    if not isinstance(scanned_sha, str) or not SHA.fullmatch(scanned_sha):
        raise ValueError("Scorecard report lacks a valid revision")
    if (scope == "candidate" or require_exact_revision) and scanned_sha != candidate_sha:
        raise ValueError("Scorecard scan did not analyze the expected commit")

    scanner = report.get("scorecard")
    if not isinstance(scanner, dict) or scanner.get("version") != "v5.3.0":
        raise ValueError("Unexpected Scorecard scanner version")
    raw_score = report.get("score")
    if (type(raw_score) not in (int, float) or not math.isfinite(raw_score)
            or not 0 <= raw_score <= 10):
        raise ValueError("Invalid Scorecard aggregate score")

    checks = report.get("checks")
    if not isinstance(checks, list):
        raise ValueError("Missing Scorecard checks")
    expected = CANDIDATE_CHECKS if scope == "candidate" else REPOSITORY_CHECKS
    scores = {}
    for check in checks:
        if not isinstance(check, dict):
            raise ValueError("Malformed Scorecard check")
        name, score = check.get("name"), check.get("score")
        if not isinstance(name, str) or name not in expected or name in scores:
            raise ValueError("Unexpected or duplicate Scorecard check")
        # Bool is an int subclass, so require the exact type.
        if type(score) is not int or not -1 <= score <= 10:
            raise ValueError("Invalid Scorecard check score")
        scores[name] = score
    if scores.keys() != expected:
        raise ValueError("Scorecard report does not contain the expected checks")

    return {
        "schema_version": 1,
        "scope": (
            "candidate_commit_selected_checks" if scope == "candidate"
            else "repository_default_branch_and_metadata"
        ),
        "repository": repository,
        "candidate_sha": candidate_sha,
        "scanned_sha": scanned_sha,
        "revision_matches_candidate": scanned_sha == candidate_sha,
        "scanner_version": scanner["version"],
        "raw_score": raw_score,
        "checks": [
            {
                "name": name,
                "score": score,
                # Unscored (-1) checks are explicitly distinct from successful checks.
                "assessment": (
                    "not_assessed" if score == -1 else
                    "maximum_score" if score == 10 else "below_maximum_score"
                ),
            }
            for name, score in sorted(scores.items())
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scope", choices=["repository", "candidate"], required=True)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--candidate-sha", required=True)
    parser.add_argument("--require-exact-revision", action="store_true",
                        help="Fail if the default branch scan is not the triggering commit")
    args = parser.parse_args()
    try:
        report = json.loads(args.input.read_text(encoding="utf-8"))
        summary = summarize(report, args.repository, args.candidate_sha, args.scope,
                            require_exact_revision=args.require_exact_revision)
    except (OSError, ValueError) as exc:
        # The input can contain scanner details; avoid echoing them into logs.
        parser.exit(1, f"Invalid or unavailable Scorecard evidence: {type(exc).__name__}\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
