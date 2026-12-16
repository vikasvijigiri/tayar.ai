"""Small process-local cache for immutable, versioned learning content.

Firestore remains the durable source of truth. This cache only avoids repeated
reads during a warm API process; entries expire quickly so editorial changes are
picked up without a deployment. Values are copied at the boundary so callers
cannot mutate cached data. Never put learner attempts or credentials here.
"""
from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
from time import monotonic
from typing import Generic, TypeVar

T = TypeVar("T")


class ContentCache(Generic[T]):
    def __init__(self, *, max_entries: int = 256, ttl_seconds: float = 60.0) -> None:
        if max_entries < 1 or ttl_seconds <= 0:
            raise ValueError("Cache bounds must be positive")
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self._entries: OrderedDict[str, tuple[float, T]] = OrderedDict()

    def get(self, key: str) -> T | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        created, value = entry
        if monotonic() - created >= self.ttl_seconds:
            self._entries.pop(key, None)
            return None
        self._entries.move_to_end(key)
        return deepcopy(value)

    def put(self, key: str, value: T) -> None:
        self._entries[key] = (monotonic(), deepcopy(value))
        self._entries.move_to_end(key)
        while len(self._entries) > self.max_entries:
            self._entries.popitem(last=False)

    def clear(self) -> None:
        self._entries.clear()


QUESTION_CACHE: ContentCache[dict | None] = ContentCache(max_entries=512, ttl_seconds=60)
QUESTION_PAGE_CACHE: ContentCache[list[dict]] = ContentCache(max_entries=64, ttl_seconds=60)
QUESTION_COUNT_CACHE: ContentCache[int] = ContentCache(max_entries=16, ttl_seconds=60)


def clear_content_caches() -> None:
    """Clear process-local content caches after an editorial publish."""
    QUESTION_CACHE.clear()
    QUESTION_PAGE_CACHE.clear()
    QUESTION_COUNT_CACHE.clear()
