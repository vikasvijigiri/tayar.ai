"""Fail closed unless AndroidJUnitRunner actually executed and passed the named ATF test."""
import json
import re
import sys
from pathlib import Path

TEST_CLASS = "ai.tayar.adaptive.audit.LoginAccessibilityTest"
TEST_NAME = "loginRootPassesAccessibilityChecks"


def summarize(result):
    statuses = re.findall(r"^INSTRUMENTATION_STATUS_CODE: (-?\d+)\s*$", result, re.M)
    runner_code = re.findall(r"^INSTRUMENTATION_CODE: (-?\d+)\s*$", result, re.M)
    identity = (
        f"INSTRUMENTATION_STATUS: class={TEST_CLASS}" in result
        and f"INSTRUMENTATION_STATUS: test={TEST_NAME}" in result
    )
    if (
        not identity or statuses.count("1") != 1 or statuses.count("0") != 1
        or statuses != ["1", "0"] or runner_code != ["-1"]
        or not re.search(r"^OK \(1 test\)\s*$", result, re.M)
        or "FAILURES!!!" in result or "INSTRUMENTATION_FAILED" in result
    ):
        raise ValueError("Android ATF instrumentation did not execute and pass its expected test")
    return {"framework": "Android Accessibility Test Framework", "scope": "unauthenticated login root",
            "tests": 1, "failures": 0, "status": "passed", "test": TEST_NAME}


def main():
    source, output = map(Path, sys.argv[1:3])
    output.unlink(missing_ok=True)
    report = summarize(source.read_text())
    output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
