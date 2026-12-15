# Authentication API contract candidate
POST /v1/auth/onboard: Authorization Bearer verified Firebase token; no body or empty object only; reject extra fields. 200 application/json {"learner_id":"UUID"} stable across retry. POST /v1/auth/link: Authorization Bearer Firebase and X-Legacy-Supabase-Token; 200 {"linked":true,"learner_id":"UUID"}. Existing link missing-credentials text preserved.
| Condition | Status | detail |
|---|---|---|
| Onboard missing bearer | 401 | Bearer access token required. |
| Link missing either token | 401 | Firebase bearer token and legacy Supabase session are both required. |
| Invalid or expired token | 401 | Invalid or expired access token. |
| Verified but unlinked protected request | 403 | Firebase account is not linked to a learner profile. |
| Mapping conflict | 409 | Account linking conflict. |
| Invalid upstream mapping | 502 | Firebase identity mapping is invalid. |
| Unconfirmed link result | 502 | Account linking could not confirm the learner profile. |
| Dependency unavailable | 503 | Authentication service is temporarily unavailable. |
Errors exact JSON detail string except FastAPI validation 422 schema to be explicitly tested and sanitized. 401 Bearer challenge required; no credential echo in validation errors; cache-control no-store for auth responses proposed. UUID canonical form, boolean true, no extra fields. Existing clients and tests must be reconciled before implementation; proposed text not asserted deployed. No retry on invalid/forbidden; bounded retry for unavailable only with idempotent operation.
