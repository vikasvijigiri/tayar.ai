import json
import sys
from pathlib import Path
from collections import Counter
p = Path(sys.argv[1])
data = json.loads(p.read_text())
findings = [{k: r.get(k) for k in ("filename", "line_number", "test_id", "issue_severity", "issue_confidence")} for r in data["results"]]
summary = {"findings": findings, "severity_counts": dict(Counter(x["issue_severity"] for x in findings)), "scanner_errors": len(data.get("errors", []))}
p.with_name("bandit-summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary))
if summary["scanner_errors"]:
    raise SystemExit("Bandit scan incomplete")
