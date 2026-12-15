"""Local integration: real Firebase emulator, ASGI routes, real PostgreSQL RPC.
REST adapter is intentionally a small test double for PostgREST, not production.
"""
import asyncio
import os
from contextlib import asynccontextmanager
from unittest.mock import patch
from uuid import UUID

import httpx
import psycopg

from app import main

PROJECT = "demo-tayar-auth"
HOST = "127.0.0.1:9099"
DSN = "postgresql://postgres:ci-only@127.0.0.1:55432/postgres"


async def run():
    if os.getenv("FIREBASE_AUTH_EMULATOR_HOST") != HOST or os.getenv("FIREBASE_PROJECT_ID") != PROJECT:
        raise RuntimeError("Loopback demo emulator required")
    if os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        raise RuntimeError("Cloud credentials prohibited")
    tokens = []
    subjects = []
    async with httpx.AsyncClient(base_url="http://" + HOST, trust_env=False) as auth_client:
        for label in ("integration-a", "integration-b"):
            response = await auth_client.post(
                "/identitytoolkit.googleapis.com/v1/accounts:signUp",
                params={"key": "demo-key"},
                json={"email": label + "@example.test", "password": "ci-only-password-123",
                      "returnSecureToken": True},
            )
            response.raise_for_status()
            body = response.json()
            tokens.append(body["idToken"])
            subjects.append(body["localId"])

    def handler(request):
        if request.url.host != "isolated-db.invalid":
            raise AssertionError("Unexpected upstream origin")
        assert request.headers["authorization"] == "Bearer ci-service"
        with psycopg.connect(DSN) as conn:
            conn.execute("SET LOCAL ROLE service_role")
            if request.url.path == "/rest/v1/rpc/provision_firebase_identity":
                import json
                subject = json.loads(request.content)["p_firebase_subject"]
                result = conn.execute(
                    "SELECT public.provision_firebase_identity(%s)", (subject,)
                ).fetchone()[0]
                return httpx.Response(200, json=str(result))
            if request.url.path == "/rest/v1/user_identities":
                subject = request.url.params["provider_subject"].removeprefix("eq.")
                assert request.url.params["provider"] == "eq.firebase"
                rows = conn.execute(
                    "SELECT app_user_id FROM public.user_identities WHERE provider='firebase' AND provider_subject=%s",
                    (subject,),
                ).fetchall()
                return httpx.Response(200, json=[{"app_user_id": str(row[0])} for row in rows])
            if request.url.path == "/rest/v1/attempts":
                owner = request.url.params["user_id"].removeprefix("eq.")
                rows = conn.execute(
                    "SELECT question_id,is_correct,elapsed_ms,answer_given,created_at FROM public.attempts WHERE user_id=%s",
                    (owner,),
                ).fetchall()
                return httpx.Response(200, json=[
                    {"question_id": str(q), "is_correct": correct, "elapsed_ms": elapsed,
                     "answer_given": answer, "created_at": created.isoformat(),
                     "questions": {"exam_id": "rrb_ntpc", "question_text": "Synthetic",
                                   "source_document": "CI fixture", "source_page": "1",
                                   "topics": {"name": "Arithmetic", "slug": "arithmetic"}}}
                    for q, correct, elapsed, answer, created in rows
                ])
            raise AssertionError("Unexpected upstream path")

    @asynccontextmanager
    async def pool(timeout):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            yield client

    env = {"FIREBASE_AUTH_ENABLED": "true", "SUPABASE_URL": "https://isolated-db.invalid",
           "SUPABASE_ANON_KEY": "ci-anon", "SUPABASE_SERVICE_ROLE_KEY": "ci-service"}
    with patch.dict(os.environ, env), patch.object(main, "pooled_http_client", pool):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://local") as client:
            learners = []
            for token in tokens:
                headers = {"Authorization": "Bearer " + token}
                ids = []
                for _ in range(3):
                    response = await client.post("/v1/auth/onboard", json={}, headers=headers)
                    assert response.status_code == 200, response.status_code
                    assert set(response.json()) == {"learner_id"}
                    ids.append(str(UUID(response.json()["learner_id"])))
                assert len(set(ids)) == 1
                learners.append(ids[0])
            assert learners[0] != learners[1]
            question = "c3000000-0000-4000-8000-000000000003"
            with psycopg.connect(DSN) as conn:
                assert conn.execute("SELECT count(*) FROM public.app_users").fetchone()[0] == 2
                for subject, learner in zip(subjects, learners, strict=True):
                    assert conn.execute(
                        "SELECT app_user_id FROM public.user_identities WHERE provider='firebase' AND provider_subject=%s",
                        (subject,),
                    ).fetchone()[0] == UUID(learner)
                conn.execute(
                    "INSERT INTO public.questions(id,exam_id,question_text,options,answer_key,source_document) VALUES (%s,'rrb_ntpc','Synthetic','[]','A','CI fixture')",
                    (question,),
                )
                for learner, correct, elapsed, answer in zip(learners, (True, False), (1000, 4000), ("A", "B"), strict=True):
                    conn.execute(
                        "INSERT INTO public.attempts(user_id,question_id,is_correct,elapsed_ms,answer_given) VALUES (%s,%s,%s,%s,%s)",
                        (learner, question, correct, elapsed, answer),
                    )
            for idx, token in enumerate(tokens):
                headers = {"Authorization": "Bearer " + token}
                response = await client.get("/v1/attempts/history", headers=headers,
                                            params={"user_id": learners[1-idx]})
                assert response.status_code == 200
                attempts = response.json()["attempts"]
                assert len(attempts) == 1
                assert attempts[0]["answer_given"] == ("A", "B")[idx]
                assert attempts[0]["elapsed_ms"] == (1000, 4000)[idx]
                response = await client.get("/v1/attempts/summary", headers=headers)
                assert response.status_code == 200
                assert response.json()["total_attempts"] == 1
                assert response.json()["overall_accuracy_pct"] == (100.0, 0.0)[idx]
            response = await client.post("/v1/auth/onboard", json={}, headers={"Authorization": "Bearer invalid-test"})
            assert response.status_code == 401
            assert response.json() == {"detail": "Invalid or expired access token."}
            with psycopg.connect(DSN) as conn:
                assert conn.execute("SELECT count(*) FROM public.app_users").fetchone()[0] == 2
                assert conn.execute("SELECT count(*) FROM public.attempts").fetchone()[0] == 2
    print("Emulator SDK + actual ASGI routes + real PostgreSQL RPC: stable identities, populated A/B history and summary, invalid token no writes verified.")


if __name__ == "__main__":
    asyncio.run(run())
