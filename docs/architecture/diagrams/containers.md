# Target containers and deployment
```mermaid
flowchart TD
 C[Android client] -->|TLS bearer| A[FastAPI modular monolith]
 W[Future staff web] -->|TLS bearer| A
 A --> V[Identity adapter]
 V --> F[Firebase / legacy auth]
 A --> D[Domain services]
 D --> R[Scoped repositories]
 R --> P[(PostgreSQL)]
 D --> H[AI adapter]
 H --> E[External AI providers]
 A --> O[Private metrics and logs]
```
Dev, staging and production must use isolated credentials and datasets. Current blueprint one free web service; target replicas only after distributed coordination and load evidence. CI immutable revision → staging → approved release → production smoke and rollback. No direct privileged client access. Data flow: token to identity provider; verified subject to mapping; scoped business data to DB; minimized non-identifying question context to AI; redacted telemetry to private sink. No raw tokens or learner PII in AI prompts/logs. Actual staging not verified.
