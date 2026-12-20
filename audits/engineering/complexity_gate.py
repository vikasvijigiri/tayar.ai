"""Check measured Radon complexity without treating inherited debt as a pass."""
import argparse
import json
from pathlib import Path

LIMIT = 30


def read_complexity(report):
    if not isinstance(report, dict) or not report:
        raise ValueError("Radon report must name scanned Python files")
    measured = {}

    def visit(path, blocks, prefix=""):
        if not isinstance(blocks, list):
            raise ValueError("Invalid Radon blocks")
        for block in blocks:
            if not isinstance(block, dict):
                raise ValueError("Invalid Radon block")
            kind, name, score = (block.get(k) for k in ("type", "name", "complexity"))
            if kind not in {"function", "method", "class"} or not isinstance(name, str) or not name or type(score) is not int or score < 1:
                raise ValueError("Invalid Radon complexity record")
            qualified = f"{prefix}.{name}" if prefix else name
            if kind == "method" and not prefix:
                owner = block.get("classname")
                if not isinstance(owner, str) or not owner:
                    raise ValueError("Method lacks class name")
                qualified = f"{owner}.{name}"
            if kind != "class":
                key = f"{path}:{qualified}"
                if key in measured and measured[key] != score:
                    raise ValueError("Conflicting Radon records")
                measured[key] = score
            for nested in ("methods", "closures", "inner_classes"):
                if nested in block:
                    visit(path, block[nested], qualified)

    for path, blocks in report.items():
        if not isinstance(path, str) or not path.startswith("backend/app/") or not path.endswith(".py"):
            raise ValueError("Unexpected Radon scan path")
        visit(path, blocks)
    if not measured:
        raise ValueError("No functions measured")
    return measured


def violations(measured, baseline):
    if not isinstance(baseline, dict) or any(
        not isinstance(key, str) or type(score) is not int or score <= LIMIT
        for key, score in baseline.items()
    ):
        raise ValueError("Invalid complexity debt baseline")
    return [
        (key, score, baseline.get(key, LIMIT))
        for key, score in sorted(measured.items())
        if score > baseline.get(key, LIMIT)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("baseline", type=Path)
    args = parser.parse_args()
    try:
        measured = read_complexity(json.loads(args.report.read_text()))
        baseline = json.loads(args.baseline.read_text())
        failures = violations(measured, baseline)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Complexity evidence invalid: {type(exc).__name__}\n")
    print(f"Measured {len(measured)} functions/methods; ceiling {LIMIT}, inherited exceptions {len(baseline)}")
    for key, score in sorted(measured.items()):
        if score > LIMIT:
            print(f"Complexity debt: {key} = {score}")
    for key, score, ceiling in failures:
        print(f"Complexity regression: {key} = {score} (ceiling {ceiling})")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
