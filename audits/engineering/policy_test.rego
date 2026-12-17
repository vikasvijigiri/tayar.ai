package tayar.release
import rego.v1
test_missing_evidence_denied if {
  not allow with input as {"candidate_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","tested_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","gates":{}}
}
test_wrong_revision_denied if {
  not allow with input as {"candidate_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","tested_sha":"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"passed","security":"passed","rollback":"passed"}}
}
test_complete_evidence_allowed if {
  allow with input as {"candidate_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","tested_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"passed","security":"passed","rollback":"passed"}}
}

test_invalid_revision_denied if {
  not allow with input as {"candidate_sha":"","tested_sha":"","gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"passed","security":"passed","rollback":"passed"}}
}

test_failed_native_denied if {
  not allow with input as {"candidate_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","tested_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","gates":{"backend":"passed","native":"failed","authenticated_e2e":"passed","visual":"passed","security":"passed","rollback":"passed"}}
}
test_skipped_authenticated_denied if {
  not allow with input as {"candidate_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","tested_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","gates":{"backend":"passed","native":"passed","authenticated_e2e":"not_run","visual":"passed","security":"passed","rollback":"passed"}}
}
test_unapproved_visual_denied if {
  not allow with input as {"candidate_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","tested_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"pending","security":"passed","rollback":"passed"}}
}
test_unverified_security_denied if {
  not allow with input as {"candidate_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","tested_sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"passed","security":"unverified","rollback":"passed"}}
}
