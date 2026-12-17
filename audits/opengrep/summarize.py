"""Publish only rule IDs, source locations, severity and counts; never matched source."""
import json
import os
import sys
from collections import Counter
from pathlib import Path

source = Path(sys.argv[1])
report = json.loads(source.read_text())
if not isinstance(report.get("results"), list) or not isinstance(report.get("errors"), list):
    raise SystemExit("Invalid scanner report")
findings = [
    {"rule": item["check_id"], "file": item["path"], "line": item["start"]["line"],
     "severity": item.get("extra", {}).get("severity", "UNKNOWN"),
     "category": item.get("extra", {}).get("metadata", {}).get("category", "baseline")}
    for item in report["results"]
]
scanned = report.get("paths", {}).get("scanned", [])
summary = {"findings": findings, "severity_counts": dict(Counter(x["severity"] for x in findings)),
           "scanner_error_count": len(report["errors"]), "files_scanned": len(scanned)}
source.with_name("summary.json").write_text(json.dumps(summary, indent=2) + "\n")
summary["category_counts"] = dict(Counter(x["category"] for x in findings))
source.with_name("summary.json").write_text(json.dumps(summary, indent=2) + "\n")
for item in findings:
    print(f"{item['severity']} {item['rule']} {item['file']}:{item['line']}")
print(f"Files scanned: {len(scanned)}; findings: {len(findings)}; scanner errors: {len(report['errors'])}")
if os.getenv("GITHUB_STEP_SUMMARY"):
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as stream:
        stream.write(f"## Opengrep baseline\nFiles scanned: {len(scanned)}; findings: {len(findings)}; scanner errors: {len(report['errors'])}.\n")
if report["errors"] or not scanned:
    raise SystemExit("Incomplete scan; do not certify")
