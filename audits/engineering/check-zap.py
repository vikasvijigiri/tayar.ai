"""Accept only reviewed non-storable content alerts on public probe paths."""
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit


def evaluate(report, status):
    if not report["site"]:
        raise ValueError("Empty ZAP report")
    alerts = []
    for site in report["site"]:
        for alert in site["alerts"]:
            # ZAP baseline promotes some informational alerts to WARN in its CLI.
            # Keep the specific reviewed rule even when its JSON risk is informational.
            if int(alert["riskcode"]) == 0 and str(alert["pluginid"]) != "10049":
                continue
            urls = [urlsplit(item["uri"]) for item in alert.get("instances", [])]
            accepted = (
                str(alert["pluginid"]) == "10049"
                and int(alert["riskcode"]) in (0, 1)
                and bool(urls)
                and all(url.scheme == "http" and url.hostname == "127.0.0.1" and url.port == 8000
                        and url.path in ("", "/", "/robots.txt", "/sitemap.xml")
                        and not url.query for url in urls)
            )
            alerts.append({"id": str(alert["pluginid"]), "risk": alert["riskcode"],
                           "paths": [url.path for url in urls], "accepted": accepted})
    summary = {"scanner_exit": status, "alerts": alerts,
               "unaccepted": sum(not item["accepted"] for item in alerts)}
    passed = status in (0, 2) and not summary["unaccepted"] and (status != 2 or bool(alerts))
    return summary, passed


if __name__ == "__main__":
    path = Path(sys.argv[1])
    summary, passed = evaluate(json.loads(path.read_text()), int(sys.argv[2]))
    path.with_name("summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))
    if not passed:
        raise SystemExit("ZAP failed or unreviewed finding")
