import json
from pathlib import Path
p = Path("audit-reports/engineering")
summary = {}
for name in ("eslint", "dependencies"):
    path = p / (name + ".json")
    if not path.exists():
        summary[name] = {"status": "missing"}
        continue
    try:
        report = json.loads(path.read_text())
        if name == "eslint":
            summary[name] = {"errors": sum(x["errorCount"] for x in report), "warnings": sum(x["warningCount"] for x in report), "files": len(report)}
            for item in report:
                for message in item.get("messages", []):
                    print(json.dumps({"file": item["filePath"].split("/mobile/")[-1], "line": message.get("line"), "rule": message.get("ruleId"), "severity": message.get("severity"), "message": message.get("message")}))
        else:
            summary[name] = report.get("summary", {})
    except (ValueError, KeyError, TypeError):
        summary[name] = {"status": "invalid"}
path = p / "duplication/jscpd-report.json"
if path.exists():
    summary["duplication"] = json.loads(path.read_text()).get("statistics", {}).get("total", {})
(p / "frontend-summary.json").write_text(json.dumps(summary, indent=2))
print(json.dumps(summary))
