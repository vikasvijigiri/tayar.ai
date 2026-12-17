package tayar.release
import rego.v1
default allow := false
allow if {
  input.candidate_sha == input.tested_sha
  every gate in ["backend", "native", "authenticated_e2e", "visual", "security", "rollback"] {
    input.gates[gate] == "passed"
  }
}
