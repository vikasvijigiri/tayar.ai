# Authentication sequence candidate
```mermaid
sequenceDiagram
 participant C as Android
 participant A as API
 participant F as Identity provider
 participant D as Database
 C->>F: Sign in
 F-->>C: ID token
 C->>A: Explicit onboard with bearer
 A->>F: Verify token and revocation
 F-->>A: Verified subject
 A->>D: Atomic provision or read mapping
 D-->>A: Stable UUID after commit
 A-->>C: Validated learner ID
```
Link variant verifies legacy token as well, resolves legacy mapping, locks learner and checks both uniqueness invariants before commit. Invalid credential stops before DB write; outage fails closed; collision preserves prior state.
