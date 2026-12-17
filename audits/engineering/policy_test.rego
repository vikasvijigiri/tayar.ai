package tayar.release
import rego.v1
test_missing_evidence_denied if {
  not allow with input as {"candidate_sha":"a","tested_sha":"a","gates":{}}
}
test_wrong_revision_denied if {
  not allow with input as {"candidate_sha":"a","tested_sha":"b","gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"passed","security":"passed","rollback":"passed"}}
}
test_complete_evidence_allowed if {
  allow with input as {"candidate_sha":"a","tested_sha":"a","gates":{"backend":"passed","native":"passed","authenticated_e2e":"passed","visual":"passed","security":"passed","rollback":"passed"}}
}
