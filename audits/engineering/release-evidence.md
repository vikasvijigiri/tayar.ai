# Release evidence evaluation

Run bash audits/engineering/evaluate-release.sh with an independently verified candidate evidence file. This evaluates OPA's existing fail-closed policy. It does not generate or attest evidence, deploy, or change protected branch settings. Never fill gates with assumed success. Production enforcement requires connecting trustworthy evidence producers and the protected deployment workflow. Do not treat this helper as an enforced release gate.
