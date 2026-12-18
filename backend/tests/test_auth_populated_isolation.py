"""Nonempty independent learner histories through actual ASGI routes."""
from fastapi.testclient import TestClient

from app import identity, main

A = "11111111-1111-4111-8111-111111111111"
B = "22222222-2222-4222-8222-222222222222"


def test_populated_history_and_summary_are_scoped_to_verified_subject(monkeypatch):
    for key, value in {"SUPABASE_URL": "https://db.example", "SUPABASE_ANON_KEY": "anon",
                       "SUPABASE_SERVICE_ROLE_KEY": "service", "FIREBASE_AUTH_ENABLED": "true"}.items():
        monkeypatch.setenv(key, value)
    def verify(token, check_revoked):
        assert check_revoked is True
        return {"uid": {"token-a": A, "token-b": B}[token]}
    monkeypatch.setattr(identity, "verify_firebase_id_token", verify)
    rows = {}
    for owner, correct, elapsed, answer, question in [(A, True, 1000, "A", A), (B, False, 4000, "B", B)]:
        rows[owner] = [{"question_id": question, "is_correct": correct, "elapsed_ms": elapsed,
                        "answer_given": answer, "created_at": "2026-01-01T00:00:00Z",
                        "questions": {"exam_id": "rrb_ntpc", "question_text": "Fixture " + answer,
                                      "source_document": "Synthetic", "source_page": "1",
                                      "topics": {"name": "Arithmetic", "slug": "arithmetic"}}}]
    seen = []
    async def ensure(uid):
        return {"id": uid}
    monkeypatch.setattr(identity, "ensure_user", ensure)
    async def read(*, user_id, limit, offset=0):
        seen.append(user_id)
        return rows[user_id]
    monkeypatch.setattr(main, "list_attempts", read)
    async def get_question(qid):
        item = rows[qid][0]["questions"]
        return {**item, "topic_name": "Arithmetic", "topic_id": "arithmetic"}
    monkeypatch.setattr(main, "get_question", get_question)
    with TestClient(main.app) as client:
        for token, owner, other, accuracy, elapsed, answer in [
            ("token-a", A, B, 100.0, 1.0, "A"), ("token-b", B, A, 0.0, 4.0, "B")
        ]:
            headers = {"Authorization": "Bearer " + token}
            response = client.get("/v1/attempts/history", params={"user_id": other}, headers=headers)
            assert response.status_code == 200
            assert response.json() == {"exam_id": "rrb_ntpc", "limit": 20, "offset": 0,
                "attempts": [{"question_id": owner, "question_text": "Fixture " + answer,
                              "topic": "Arithmetic", "is_correct": accuracy == 100,
                              "answer_given": answer, "elapsed_ms": int(elapsed * 1000),
                              "created_at": "2026-01-01T00:00:00Z", "source_document": "Synthetic",
                              "source_page": "1"}]}
            assert other not in response.text
            response = client.get("/v1/attempts/summary", params={"user_id": other}, headers=headers)
            assert response.status_code == 200
            body = response.json()
            assert body == {"total_attempts": 1, "overall_accuracy_pct": accuracy,
                            "last_5_accuracy_pct": accuracy, "average_time_seconds": elapsed,
                            "repeat_accuracy_pct": None, "recent_attempts": 1, "weakest_topic": None,
                            "topic_performance": [{"slug": "arithmetic", "topic": "Arithmetic",
                                                   "attempts": 1, "accuracy_pct": accuracy,
                                                   "average_time_seconds": elapsed}],
                            "data_window": "latest 1000 attempts", "exam_id": "rrb_ntpc"}
    assert seen == [A, A, B, B]
