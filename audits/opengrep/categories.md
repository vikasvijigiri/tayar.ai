# Expanded audit scope

32 total rules (8 baseline + 26 additional). Report-only until triage. Rules are original local patterns; no third-party rule pack.

| Category | Static signals | Residual verification |
|---|---|---|
| Authentication bypass | unverified JWT and literal bearer | provider/revocation and negative auth tests |
| Hardcoded credentials | literal assignments | Gitleaks including history |
| Sensitive logging | credential variable logging | runtime log inspection |
| Injection | SQL interpolation and direct NoSQL filters | taint analysis and API tests |
| Access control | wildcard credentialed CORS | two-user authorization and lifecycle tests |
| Token storage | AsyncStorage token keys | APK and device storage checks |
| SSRF | direct request-derived HTTP target | allowlist and controlled network tests |
| API response | direct JSON chaining | malformed response tests |
| Timeouts | requests without timeout and direct fetch | network failure tests |
| Cryptography | weak hashing and random identifiers | review security use and entropy |
| Input validation | unsafe YAML and raw HTML | API schemas and fuzzing |
| React Native | wildcard WebView origin | MobSF/device inspection |
| Architecture | direct Firestore and Firebase imports | dependency graph and import rules |
| Error handling | bare except and empty catch | fault injection |
| Production debug | debug/reload/debugger patterns | signed build inspection |

A clean result does not establish absence of vulnerabilities. Do not execute fixture code. Findings are sanitized, and require human contextual triage. No release gate until rule tests and baseline are verified.
