#!/usr/bin/env python3
"""Fail closed on missing or insufficient full application line coverage."""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REQUIRED_PERCENT = 90


def line_counts(report: Path) -> tuple[int, int]:
    root = ET.parse(report).getroot()
    if root.tag != "coverage":
        raise ValueError("Expected the coverage.py XML root")
    numbers = [root.get(key, "") for key in ("lines-covered", "lines-valid")]
    if not all(re.fullmatch(r"[0-9]+", number) for number in numbers):
        raise ValueError("Missing or invalid coverage.py executable line counts")
    covered, total = map(int, numbers)
    if total <= 0 or covered > total:
        raise ValueError("Expected positive, consistent application line counts")
    return covered, total


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args(argv)
    try:
        covered, total = line_counts(args.report)
    except (OSError, ET.ParseError, ValueError) as exc:
        print(f"Cannot verify release coverage ({type(exc).__name__})", file=sys.stderr)
        return 1

    print(f"Application line coverage: {covered}/{total} ({100 * covered / total:.2f}%)")
    # Exact integer comparison. A rate just below 90% must not pass due to
    # rounding from the XML line-rate attribute or the human-readable report.
    if 100 * covered < REQUIRED_PERCENT * total:
        print(f"Release coverage is below {REQUIRED_PERCENT}%", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
