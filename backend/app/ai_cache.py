"""Deterministic keys and safety checks for generated learning content.

The durable source of truth for generated content is Firestore.  This module
contains only provider-independent keying and boundary validation so a caller
can safely use either Firestore or a process-local cache without accidentally
including an answer key in a learner-facing artifact.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


AI_CACHE_SCHEMA_VERSION = "v1"


def content_hash(*, question_id: str, prompt_inputs: dict[str, Any]) -> str:
    """Return a stable digest for all verified inputs to a generation.

    ``prompt_inputs`` must contain only data safe to use as generation input;
    callers should pass the verified solution steps, not a client-provided
    answer.  Sorting and compact JSON make equivalent payloads share a key.
    """
    material = {
        "question_id": str(question_id),
        "prompt_inputs": prompt_inputs,
    }
    encoded = json.dumps(
        material, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def generation_cache_key(
    *,
    question_id: str,
    prompt_inputs: dict[str, Any],
    provider: str,
    model: str,
    prompt_version: str,
    task: str = "hint",
) -> str:
    """Build a versioned key that changes when generation inputs change."""
    digest = content_hash(question_id=question_id, prompt_inputs=prompt_inputs)
    return ":".join(
        (
            "ai",
            AI_CACHE_SCHEMA_VERSION,
            task.strip().lower(),
            str(question_id),
            digest,
            provider.strip().lower(),
            model.strip(),
            prompt_version.strip(),
        )
    )


def validate_generated_result(result: Any) -> dict[str, str | None]:
    """Validate and project a provider result into a safe learner payload.

    Answer keys and grading fields are deliberately rejected rather than
    silently cached.  This prevents a future cache integration from turning a
    provider response or malformed fixture into an answer-key disclosure.
    """
    if not isinstance(result, dict):
        raise ValueError("Generated result must be an object")
    forbidden = {"answer", "answer_key", "correct_answer", "is_correct"}
    if forbidden.intersection(result):
        raise ValueError("Generated result contains restricted grading fields")
    hint = result.get("hint")
    if not isinstance(hint, str) or not hint.strip():
        raise ValueError("Generated result must contain a non-empty hint")
    provider = result.get("provider")
    if provider is not None and not isinstance(provider, str):
        raise ValueError("Generated provider must be a string")
    return {"hint": hint.strip(), "provider": provider}

