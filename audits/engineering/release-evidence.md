# Release evidence evaluation

The Mobile E2E manual workflow has an explicit require_authenticated input. Use it only with dedicated non-production Firebase credentials and a test backend. Missing credentials, skipped authenticated navigation, invalid JUnit or missing candidate provenance must fail. Automatic branch audits intentionally exclude authentication secrets.

The OPA helper evaluates independently verified evidence: bash audits/engineering/evaluate-release.sh path/to/evidence.json. It does not generate evidence or deploy. Production enforcement still needs trusted evidence producers and protected deployment configuration. Do not mark any gate passed without actual evidence. Human approval of visual baselines remains mandatory.
