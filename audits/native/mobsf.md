# APK security scan

The scanner client is prepared for a trusted self-hosted MobSF endpoint. Set MOBSF_URL and MOBSF_API_KEY in a protected execution environment, then run python audits/native/mobsf-scan.py path/to/release.apk private-report.json. Only submit an APK to an authorized scanner. Reports may contain sensitive implementation details; do not publish them publicly. Actual scanner availability, response schema and APK analysis are unverified. No production release gate is claimed.
