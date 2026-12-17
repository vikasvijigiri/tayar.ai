# ZAP exception register

Rule 10049 (Non-Storable Content) is reported as a baseline WARN even when the JSON risk code is informational. Accept this rule only at informational or low risk on local unauthenticated root, robots.txt and sitemap.xml probe paths. These endpoints intentionally use no-store. Keep the original scanner exit and alert evidence. Other non-informational alerts, scanner failures and unexpected paths fail the job. An exit code 2 with no reviewed alert fails closed. This is not authenticated API security acceptance.
