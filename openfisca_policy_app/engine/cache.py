"""Cache keys and a bounded in-process result cache.

The key formula is the one of ``ceq_tunisie.moteur.simulation.cle_de_cache`` (first 16 hex digits of the
SHA-256 of the JSON dump, keys sorted, ``default=str``); the *content* is supplied by the country
(:meth:`Country.cache_content`), so an adapter keeps its keys bit for bit.
"""

from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from collections.abc import Mapping


def cache_key(content: Mapping) -> str:
    """Stable 16-hex-digit fingerprint of ``content`` (JSON-serialisable, ``str`` as fallback).

    >>> cache_key({"options": {"variant": "reference"}, "changes": []})
    '203f98e308ea8db0'
    """
    return hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()[:16]


class ResultCache:
    """Least-recently-used mapping ``key -> value`` holding at most ``size`` entries (process memory only).

    >>> c = ResultCache(size=1); c["a"] = 1; c["b"] = 2
    >>> "a" in c, c.get("b")
    (False, 2)
    """

    def __init__(self, size: int = 8):
        if size < 1:
            raise ValueError("size must be at least 1")
        self.size = size
        self._entries: OrderedDict = OrderedDict()

    def __contains__(self, key) -> bool:
        return key in self._entries

    def __len__(self) -> int:
        return len(self._entries)

    def get(self, key, default=None):
        if key not in self._entries:
            return default
        self._entries.move_to_end(key)
        return self._entries[key]

    def __setitem__(self, key, value) -> None:
        self._entries[key] = value
        self._entries.move_to_end(key)
        while len(self._entries) > self.size:
            self._entries.popitem(last=False)

    def clear(self) -> None:
        self._entries.clear()
