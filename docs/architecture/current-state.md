# Current state source audit
Baseline 7ef8d56fcf6bcc2d6009a3e362511928249f1b24. Source inspected: render.yaml, backend/supabase/schema.sql, backend/app/identity.py, backend/app/learner.py, mobile/package.json.
- Android Expo 57, React Native 0.86.3, native Firebase 20.1.0. No deployed staff portal established.
- Render blueprint free, Python 3.12.6, uvicorn, health endpoint, 100 HTTP connections, 20 keepalive, 100 inflight, 250ms admission timeout. These are configuration values not capacity evidence. Firebase configuration absent from blueprint; live settings unknown.
- Base schema exams/topics/questions/attempts, RLS enabled, direct question access denied, legacy own-attempt read. Identity migrations change attempts FK to app_users; live migration state unknown.
- Identity resolver defaults Firebase off, queries service-role mapping with limit 1, legacy fallback; onboarding and strict duplicate/error handling gaps remain RED.
- Learner router defaults disabled, RRB-only literal, practice/revision/export, service-role RPCs and ownership filters. No tenant/role boundary established in inspected files.
- Existing AI provider order Groq/Gemini/Cerebras and breaker configuration; distributed coordination not established.
No live database, provider configuration or runtime capacity certification in this audit.
