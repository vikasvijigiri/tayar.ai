"""Read-only Git ancestry gate for the main-authoritative release policy."""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def _git(repository: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repository), *args], check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def verify(repository: Path, main: str, develop: str, max_lag: int = 2) -> int:
    """Return main first-parent lag; reject divergence or more than two release commits."""
    if max_lag not in (0, 1, 2):
        raise ValueError("Permanent branch lag limit must be at most two release commits.")
    main_sha = _git(repository, "rev-parse", "--verify", "--end-of-options", f"{main}^{{commit}}")
    develop_sha = _git(repository, "rev-parse", "--verify", "--end-of-options", f"{develop}^{{commit}}")
    try:
        _git(repository, "merge-base", "--is-ancestor", develop_sha, main_sha)
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 1:
            raise ValueError("develop is ahead of or divergent from main; synchronize without rewriting history.") from None
        raise
    lag = int(_git(repository, "rev-list", "--first-parent", "--count", f"{develop_sha}..{main_sha}"))
    if lag > max_lag:
        raise ValueError(f"develop is {lag} first-parent release commits behind main; maximum is {max_lag}.")
    return lag


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path("."))
    parser.add_argument("--main", default="refs/remotes/origin/main")
    parser.add_argument("--develop", default="refs/remotes/origin/develop")
    args = parser.parse_args()
    try:
        lag = verify(args.repository, args.main, args.develop)
    except (ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Permanent branch synchronization failed: {exc}\n")
    print(f"Permanent branch synchronization passed: develop is {lag} first-parent release commits behind main.")


if __name__ == "__main__":
    main()
