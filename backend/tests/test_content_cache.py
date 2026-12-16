from __future__ import annotations

import time

from app.content_cache import ContentCache


def test_cache_copies_values_and_evicts_lru():
    cache = ContentCache[dict](max_entries=2, ttl_seconds=10)
    original = {"options": ["A", "B"]}
    cache.put("a", original)
    original["options"].append("C")
    value = cache.get("a")
    assert value == {"options": ["A", "B"]}
    value["options"].append("D")
    assert cache.get("a") == {"options": ["A", "B"]}

    cache.put("b", {"id": "b"})
    cache.put("c", {"id": "c"})
    assert cache.get("a") is None
    assert cache.get("b") == {"id": "b"}


def test_cache_expires_entries():
    cache = ContentCache[str](max_entries=2, ttl_seconds=0.001)
    cache.put("question", "verified")
    time.sleep(0.01)
    assert cache.get("question") is None
