# Proposed system context
```mermaid
flowchart LR
 L[Learner Android] --> A[FastAPI application]
 F[Faculty and college portal - proposed] --> A
 O[Operator portal - proposed] --> A
 A --> I[Firebase identity]
 A --> P[(PostgreSQL)]
 A --> M[AI provider adapters]
 A --> T[Private observability]
```
All protected access crosses API authorization. Legacy identity migration remains supported until verified cutover. Diagram is target context, not deployed topology proof.
