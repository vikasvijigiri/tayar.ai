package tayar.release
import rego.v1
default allow := false
allow if {
  regex.match("^[0-9a-f]{40}$", input.candidate_sha)
  input.candidate_sha == input.tested_sha
  every gate in ["backend", "native", "authenticated_e2e", "visual", "security", "rollback"] {
    input.gates[gate] == "passed"
  }
}
