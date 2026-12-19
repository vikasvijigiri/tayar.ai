# Gitleaks history scan

The earlier PR action inferred a commit range that was not available in the checkout and reported only a partial scan. Replace that wrapper with the same direct Gitleaks container invocation already verified by the engineering audit. Require full history, redact findings, and fail on scanner errors or detected leaks. This scans history reachable from the candidate checkout; it does not assert a scan of every unrelated branch. The job no longer needs permission to write pull requests.

Failed job: https://github.com/vikasvijigiri/tayar.ai/actions/runs/50166123331/job/154701686787
