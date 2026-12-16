from __future__ import annotations

import pytest

from app.ai_cache import content_hash, generation_cache_key, validate_generated_result


def test_content_hash_is_order_independent_and_changes_with_inputs():
    first = content_hash(
        question_id="q1",
        prompt_inputs={"topic": "math", "steps": ["add", "divide"]},
    )
    equivalent = content_hash(
        question_id="q1",
        prompt_inputs={"steps": ["add", "divide"], "topic": "math"},
    )
    changed = content_hash(
        question_id="q1",
        prompt_inputs={"topic": "math", "steps": ["add", "subtract"]},
    )
    assert first == equivalent
    assert first != changed


def test_generation_key_changes_on_model_or_prompt_version():
    common = {
        "question_id": "q1",
        "prompt_inputs": {"steps": ["verified step"]},
        "provider": "groq",
        "model": "model-a",
        "prompt_version": "p1",
    }
    assert generation_cache_key(**common) != generation_cache_key(**{**common, "model": "model-b"})
    assert generation_cache_key(**common) != generation_cache_key(**{**common, "prompt_version": "p2"})


def test_generated_result_projection_rejects_answer_key():
    with pytest.raises(ValueError, match="restricted"):
        validate_generated_result({"hint": "nudge", "answer_key": "B"})


def test_generated_result_projection_strips_whitespace_and_private_fields():
    assert validate_generated_result({"hint": "  nudge  ", "provider": "groq", "debug": "x"}) == {
        "hint": "nudge",
        "provider": "groq",
    }

