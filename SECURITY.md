# Security policy

## Reporting a vulnerability

Do not disclose vulnerabilities, credentials, exploit details, or learner data in public issues, pull requests, or chat logs.

Use the repository's [Security advisories page](https://github.com/vikasvijigiri/tayar.ai/security/advisories) to check whether private vulnerability reporting is available. If GitHub displays a **Report a vulnerability** option, follow its private reporting process; see the [official GitHub private vulnerability reporting guide](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/report-privately). If private reporting is not available, contact the repository owner privately to establish a secure reporting channel before transmitting details. Channel availability must be confirmed by the owner.

Include the affected application version or commit, expected and observed behavior, impact, and a minimal sanitized reproduction. Never attach real learner data, OTPs, tokens, passwords, signing material, or service-account credentials. Avoid testing destructive, high-load, or unauthorized scenarios against production; use an isolated, nonproduction environment.

## Coordinated disclosure

Allow the maintainer to triage the reported issue, verify the impact, and agree on an appropriate disclosure approach before making sensitive details public. No response-time commitment or supported-version guarantee is currently established. If credentials are exposed, stop further dissemination, rotate the affected credentials using authorized controls, and notify the owner through an established private channel.

For general background on responsible disclosure and published fixes, see [GitHub repository security advisories](https://docs.github.com/en/code-security/concepts/vulnerability-reporting-and-management/repository-security-advisories).
