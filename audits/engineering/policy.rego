package tayar.release
import rego.v1

# This is an offline decision on evidence from the trusted collector.
# Deployment authorization is separate: enforce on protected main and a
# protected deployment environment, after independent evidence producers run.
default allow := false

required_checks := {
  "backend": [
    [
      ".github/workflows/engineering-audit.yml",
      "python",
      "Current Firebase security contract tests"
    ],
    [
      ".github/workflows/engineering-audit.yml",
      "python",
      "Full backend tests and coverage"
    ],
    [
      ".github/workflows/engineering-audit.yml",
      "python",
      "Enforce 90 percent application line coverage for release"
    ],
    [
      ".github/workflows/engineering-audit.yml",
      "python",
      "Ruff baseline"
    ]
  ],
  "native": [
    [
      ".github/workflows/engineering-audit.yml",
      "component-tests",
      "Rendered component tests and coverage"
    ],
    [
      ".github/workflows/mobile-e2e.yml",
      "Android emulator UI regression",
      "Sign QA app and instrumentation APKs with one verified QA key"
    ],
    [
      ".github/workflows/mobile-e2e.yml",
      "Android emulator UI regression",
      "Upload installable Android APK"
    ],
    [
      ".github/workflows/mobile-e2e.yml",
      "Android emulator UI regression",
      "Verify final APK least-privilege manifest"
    ],
    [
      ".github/workflows/mobile-e2e.yml",
      "Android emulator UI regression",
      "Run Maestro flows on hosted Android emulator"
    ],
    [
      ".github/workflows/mobile-e2e.yml",
      "Android emulator UI regression",
      "Record candidate provenance"
    ]
  ],
  "authenticated_e2e": [
    [
      ".github/workflows/mobile-e2e.yml",
      "Android emulator UI regression",
      "Enforce authenticated acceptance evidence when requested"
    ]
  ],
  "visual": [
    [
      ".github/workflows/mobile-e2e.yml",
      "Android emulator UI regression",
      "Enforce approved visual baseline when requested"
    ]
  ],
  "security": [
    [
      ".github/workflows/engineering-audit.yml",
      "python",
      "Bandit baseline"
    ],
    [
      ".github/workflows/engineering-audit.yml",
      "supply-chain (trivy)",
      "Trivy filesystem"
    ],
    [
      ".github/workflows/engineering-audit.yml",
      "local-api",
      "ZAP passive baseline with reviewed cache exception"
    ],
    [
      ".github/workflows/security.yml",
      "python-audit",
      "Audit resolved Python development dependencies"
    ],
    [
      ".github/workflows/security.yml",
      "python-audit",
      "Audit resolved Python engineering dependencies"
    ],
    [
      ".github/workflows/security.yml",
      "python-audit",
      "Audit resolved Python vulnerability scanner dependencies"
    ],
    [
      ".github/workflows/security.yml",
      "npm-audit",
      "Audit production JavaScript dependencies"
    ],
    [
      ".github/workflows/security.yml",
      "Gitleaks repository and change scan",
      "Scan full reachable candidate history"
    ],
    [
      ".github/workflows/security.yml",
      "CodeQL static analysis (python)",
      "Analyze source"
    ],
    [
      ".github/workflows/security.yml",
      "CodeQL static analysis (javascript-typescript)",
      "Analyze source"
    ],
    [
      ".github/workflows/opengrep.yml",
      "audit",
      "Scan application and generate JSON"
    ],
    [
      ".github/workflows/mobile-e2e.yml",
      "MobSF local APK static analysis",
      "Scan APK using ephemeral local MobSF"
    ]
  ],
  "rollback": [
    [
      ".github/workflows/release-rollback.yml",
      "Staging rollback rehearsal",
      "Verify previous candidate restored and healthy"
    ]
  ],
  "production_apk": [
    [
      ".github/workflows/android-apk.yml",
      "Verify exact production APK and fresh emulator launch",
      "Require production signing and exact source revision"
    ],
    [
      ".github/workflows/android-apk.yml",
      "Verify exact production APK and fresh emulator launch",
      "Download exact production build artifact from this workflow run"
    ],
    [
      ".github/workflows/android-apk.yml",
      "Verify exact production APK and fresh emulator launch",
      "Independently verify artifact provenance, certificate, checksum and manifest"
    ],
    [
      ".github/workflows/android-apk.yml",
      "Verify exact production APK and fresh emulator launch",
      "Install, launch and relaunch verified production APK"
    ],
    [
      ".github/workflows/android-apk.yml",
      "Verify exact production APK and fresh emulator launch",
      "Publish exact production candidate smoke evidence"
    ]
  ]
}

allowed_events := {
  ".github/workflows/engineering-audit.yml": [
    "workflow_dispatch"
  ],
  ".github/workflows/security.yml": [
    "push"
  ],
  ".github/workflows/opengrep.yml": [
    "push",
    "workflow_dispatch"
  ],
  ".github/workflows/mobile-e2e.yml": [
    "workflow_dispatch"
  ],
  ".github/workflows/release-rollback.yml": [
    "workflow_dispatch"
  ],
  ".github/workflows/android-apk.yml": [
    "workflow_dispatch"
  ]
}

allow if {
  count(deny) == 0
}

valid_candidate if {
  input.schema_version == 3
  regex.match("^[0-9a-f]{40}$", input.candidate_sha)
  input.tested_sha == input.candidate_sha
  regex.match("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", input.repository)
  input.ref == "main"
}

valid_check(check) if {
  check.status == "passed"
  check.run_conclusion == "success"
  check.candidate_sha == input.candidate_sha
  check.repository == input.repository
  check.ref == input.ref
  check.event in allowed_events[check.workflow]
  is_number(check.run_id)
  check.run_id > 0
  check.run_id == floor(check.run_id)
  is_number(check.run_attempt)
  check.run_attempt > 0
  check.run_attempt == floor(check.run_attempt)
  is_number(check.job_id)
  check.job_id > 0
  check.job_id == floor(check.job_id)
}

check_matches(required, check) if {
  check.workflow == required[0]
  check.job == required[1]
  check.step == required[2]
  valid_check(check)
}

valid_gate(gate) if {
  record := input.gates[gate]
  record.status == "passed"
  is_array(record.checks)
  count(record.checks) == count(required_checks[gate])
  every required in required_checks[gate] {
    matches := [check | some check in record.checks; check_matches(required, check)]
    count(matches) == 1
  }
}

valid_workflow_attempt(workflow) if {
  attempts := {[check.run_id, check.run_attempt] |
    some gate in object.keys(required_checks)
    some check in input.gates[gate].checks
    check.workflow == workflow
  }
  count(attempts) == 1
}

deny contains "Candidate must be the exact tested main revision with evidence schema v3" if {
  not valid_candidate
}

deny contains message if {
  some gate in object.keys(required_checks)
  not valid_gate(gate)
  message := sprintf("Missing or unverified release gate: %s", [gate])
}

deny contains message if {
  some workflow in object.keys(allowed_events)
  not valid_workflow_attempt(workflow)
  message := sprintf("Missing or conflicting workflow attempt provenance: %s", [workflow])
}

