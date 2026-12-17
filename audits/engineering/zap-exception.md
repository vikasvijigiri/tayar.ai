# ZAP exception register

Only rule 10049 (Non-Storable Content), low risk, on local unauthenticated root, robots.txt and sitemap.xml probe paths is accepted. These endpoints intentionally use no-store, and missing crawler metadata is expected for an API. Preserve the original scanner exit and alert evidence. All other non-informational alerts, scanner failures and unexpected paths fail the job. This is not an authenticated API security audit.
