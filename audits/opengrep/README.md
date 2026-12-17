# Opengrep static analysis

Initial report-only integration for Python and React Native source. Version v1.16.0 is pinned for reproducibility, not claimed to be the latest. Custom rules are authored in this repository; no restricted external rule registry is used. The scanner is open source. See https://github.com/opengrep/opengrep and https://www.opengrep.dev/docs/commands.html.

Run from the repository root after installing the pinned version:
```sh
mkdir -p audit-reports/opengrep
opengrep scan --test --config audits/opengrep/rules/python.yml audits/opengrep/fixtures/python.py
opengrep scan --test --config audits/opengrep/rules/frontend.yml audits/opengrep/fixtures/frontend.ts
opengrep scan --config audits/opengrep/rules --json --output audit-reports/opengrep/results.json backend/app mobile/App.tsx mobile/src
python3 audits/opengrep/summarize.py audit-reports/opengrep/results.json
```

Fixtures are deliberately insecure examples for static matching only; never execute them. CI uploads sanitized metadata, not matched source snippets. Scanner errors or zero scanned files fail CI. Findings are not yet enforced until reviewed and baselined. Do not commit raw reports. This starter rule set does not certify general security or complete SAST coverage. Installation signature verification and action SHA pinning remain follow-up tasks.
