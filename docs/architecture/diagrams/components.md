# Component dependencies
```mermaid
flowchart TD
 HTTP[HTTP routers] --> UC[Application use cases]
 UC --> POL[Domain policies]
 UC --> PORT[Repository and provider ports]
 AD[Infrastructure adapters] --> PORT
 AD --> DB[(Database)]
 AD --> EXT[External providers]
 ROOT[Composition root] --> UC
 ROOT --> AD
```
Arrows represent dependencies except external calls. Authorization is enforced by use cases, not solely middleware.
