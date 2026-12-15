# Logical ERD candidate
Existing entities: app_users, user_identities, exams, topics, questions, attempts, practice_sessions, practice_session_answers. Proposed entities below are logical, not migrations.
```mermaid
erDiagram
 APP_USER ||--o{ USER_IDENTITY : maps
 APP_USER ||--o{ ATTEMPT : owns
 EXAM ||--o{ TOPIC : contains
 EXAM ||--o{ QUESTION : contains
 QUESTION ||--o{ ATTEMPT : answered
 APP_USER ||--o{ MEMBERSHIP : joins
 INSTITUTION ||--o{ MEMBERSHIP : grants
 INSTITUTION ||--o{ COHORT : owns
 COHORT ||--o{ COHORT_MEMBER : contains
 MEMBERSHIP ||--o{ COHORT_MEMBER : participates
 APP_USER ||--o{ ASSESSMENT_RUN : completes
 ASSESSMENT_VERSION ||--o{ ASSESSMENT_RUN : defines
 ASSESSMENT_RUN ||--o{ SKILL_EVIDENCE : produces
 SKILL ||--o{ SKILL_EVIDENCE : measures
 APP_USER ||--o{ CAREER_RECOMMENDATION : receives
 APP_USER ||--o{ ENTITLEMENT : holds
```
Global learner UUID immutable; provider+subject unique; institution+user membership unique with role grants separate if multiple roles required. Cohort membership must reference same institution via composite keys. Learner-owned evidence persists after leaving institution; institutional visibility revoked. Assessment versions immutable after publication; score provenance references version and run. Entitlements scope, expiry and source recorded. Audit events append-only with restricted access and retention. Content licence and question version required before public use. Deletion/retention, indexes, physical types and migration strategy pending LLD. Existing schema is not asserted to match this target.
