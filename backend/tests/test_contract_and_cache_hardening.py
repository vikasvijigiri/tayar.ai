import asyncio

import pytest
from fastapi import HTTPException

from app import main


@pytest.fixture(autouse=True)
def isolate_in_memory_registries():
    main._hint_cache.clear()
    main._hint_locks.clear()
    main._hint_lock_refs.clear()
    main._hint_requests.clear()
    yield
    main._hint_cache.clear()
    main._hint_locks.clear()
    main._hint_lock_refs.clear()
    main._hint_requests.clear()


def valid_question():
    return {
        "id": "q-1",
        "exam_id": "rrb_ntpc",
        "question_text": "A valid question?",
        "options": ["A) one", "B) two", "C) three", "D) four"],
        "source_document": "official-paper.pdf",
        "source_page": 4,
    }


def test_public_question_contract_accepts_verified_question():
    main._validate_public_questions([valid_question()], "rrb_ntpc")


@pytest.mark.parametrize(
    "mutate",
    [
        lambda row: row.update(id=" "),
        lambda row: row.update(exam_id="other"),
        lambda row: row.update(question_text=" "),
        lambda row: row.update(options=["A", "B", "C"]),
        lambda row: row.update(options=["A", "B", "C", " "]),
        lambda row: row.update(source_document=""),
        lambda row: row.update(source_page=" "),
    ],
)
def test_public_question_contract_rejects_invalid_fields(mutate):
    row = valid_question()
    mutate(row)
    with pytest.raises(HTTPException) as error:
        main._validate_public_questions([row], "rrb_ntpc")
    assert error.value.status_code == 502


def test_public_question_contract_rejects_duplicate_ids():
    with pytest.raises(HTTPException) as error:
        main._validate_public_questions([valid_question(), valid_question()], "rrb_ntpc")
    assert error.value.status_code == 502
    assert "duplicate question IDs" in error.value.detail


@pytest.mark.parametrize(
    "mutate",
    [
        lambda row: row.update(question_id=""),
        lambda row: row.update(is_correct=1),
        lambda row: row.update(elapsed_ms=-1),
        lambda row: row.update(elapsed_ms=True),
        lambda row: row.update(questions=[]),
    ],
)
def test_attempt_contract_rejects_invalid_base_fields(mutate):
    row = {"question_id": "q-1", "is_correct": True, "elapsed_ms": 1000, "questions": None}
    mutate(row)
    with pytest.raises(HTTPException) as error:
        main._validate_attempt_rows([row])
    assert error.value.status_code == 502


def valid_history_attempt():
    return {
        "question_id": "q-1",
        "is_correct": True,
        "elapsed_ms": 1000,
        "answer_given": "A",
        "created_at": "2026-11-30T10:00:00Z",
        "questions": {
            "question_text": "Question?",
            "source_document": "paper.pdf",
            "source_page": 4,
            "topics": {"name": "Arithmetic"},
        },
    }


def test_attempt_history_contract_accepts_complete_row():
    main._validate_attempt_rows([valid_history_attempt()], require_history_details=True)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda row: row.update(answer_given="E"),
        lambda row: row.update(created_at=" "),
        lambda row: row.update(questions=None),
        lambda row: row["questions"].update(question_text=" "),
        lambda row: row["questions"].update(source_document=""),
        lambda row: row["questions"].update(source_page=" "),
        lambda row: row["questions"].update(topics=[]),
    ],
)
def test_attempt_history_contract_rejects_missing_or_malformed_details(mutate):
    row = valid_history_attempt()
    mutate(row)
    with pytest.raises(HTTPException) as error:
        main._validate_attempt_rows([row], require_history_details=True)
    assert error.value.status_code == 502


def test_hint_cache_expires_entries(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(main, "monotonic", lambda: clock[0])
    monkeypatch.setattr(main, "HINT_CACHE_TTL_SECONDS", 5)
    main._store_cached_hint("old", {"hint": "stale"})
    clock[0] = 106.0
    assert main._get_cached_hint("old") is None
    assert not main._hint_cache


def test_hint_cache_evicts_least_recently_used(monkeypatch):
    monkeypatch.setattr(main, "HINT_CACHE_MAX_ENTRIES", 2)
    main._store_cached_hint("a", {"hint": "A"})
    main._store_cached_hint("b", {"hint": "B"})
    assert main._get_cached_hint("a") == {"hint": "A"}
    main._store_cached_hint("c", {"hint": "C"})
    assert "a" in main._hint_cache
    assert "b" not in main._hint_cache
    assert "c" in main._hint_cache


def test_hint_lock_registry_evicts_idle_lock_when_full(monkeypatch):
    monkeypatch.setattr(main, "HINT_LOCK_MAX_ENTRIES", 1)
    first = main._get_hint_lock("first")
    assert first is not None
    main._release_hint_lock("first", first)
    second = main._get_hint_lock("second")
    assert second is not None
    assert "first" not in main._hint_locks
    assert main._hint_locks["second"] is second


def test_hint_lock_registry_fails_closed_when_all_locks_are_busy(monkeypatch):
    monkeypatch.setattr(main, "HINT_LOCK_MAX_ENTRIES", 1)
    first = main._get_hint_lock("first")
    assert first is not None

    async def exercise():
        await first.acquire()
        try:
            assert main._get_hint_lock("second") is None
        finally:
            first.release()

    asyncio.run(exercise())


def test_hint_rate_limit_registry_evicts_oldest_user(monkeypatch):
    monkeypatch.setattr(main, "HINT_RATE_LIMIT_MAX_USERS", 1)
    assert main._consume_hint_request("user-a") is None
    assert main._consume_hint_request("user-b") is None
    assert list(main._hint_requests) == ["user-b"]


def test_hint_lock_registry_does_not_evict_a_lock_with_queued_waiters(monkeypatch):
    monkeypatch.setattr(main, "HINT_LOCK_MAX_ENTRIES", 1)

    async def exercise():
        first = main._get_hint_lock("shared")
        assert first is not None
        second = main._get_hint_lock("shared")
        assert second is first
        await first.acquire()
        try:
            # The second reservation represents a waiter, even before it is scheduled.
            assert main._get_hint_lock("different") is None
            assert main._hint_lock_refs["shared"] == 2
        finally:
            first.release()
            main._release_hint_lock("shared", first)
            main._release_hint_lock("shared", second)
        assert "shared" not in main._hint_locks
        assert not main._hint_lock_refs

    asyncio.run(exercise())



def test_hint_cache_key_changes_when_model_configuration_changes(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER_ORDER", "groq,gemini")
    monkeypatch.setenv("GROQ_MODEL", "model-a")
    first = main._build_hint_cache_key("question-1", "nudge", ["step"], "Arithmetic")

    monkeypatch.setenv("GROQ_MODEL", "model-b")
    second = main._build_hint_cache_key("question-1", "nudge", ["step"], "Arithmetic")
    assert first != second


def test_hint_cache_key_changes_when_provider_fallback_order_changes(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER_ORDER", "groq,gemini")
    first = main._build_hint_cache_key("question-1", "method", ["step"], "Arithmetic")

    monkeypatch.setenv("AI_PROVIDER_ORDER", "gemini,groq")
    second = main._build_hint_cache_key("question-1", "method", ["step"], "Arithmetic")
    assert first != second


def test_hint_cache_key_is_stable_for_identical_generation_inputs(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER_ORDER", "groq,gemini")
    first = main._build_hint_cache_key("question-1", "steps", ["step"], "Arithmetic")
    second = main._build_hint_cache_key("question-1", "steps", ["step"], "Arithmetic")
    assert first == second
