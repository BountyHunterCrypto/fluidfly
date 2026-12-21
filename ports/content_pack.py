# SPDX-License-Identifier: Apache-2.0
"""Content-pack port: named read-only byte blobs supplied to adapters."""
from __future__ import annotations

from typing import Dict, Iterable, Optional, Protocol, Sequence, Tuple, runtime_checkable

__all__ = ["ContentPack", "StaticContentPack", "MemoryContentPack"]


@runtime_checkable
class ContentPack(Protocol):
    """Read-only mapping from string keys to byte blobs."""

    def get(self, key: str) -> Optional[bytes]:
        """Return the bytes for ``key`` or None when absent."""
        ...

    def keys(self) -> Tuple[str, ...]:
        """Return all available keys in deterministic order."""
        ...


class StaticContentPack:
    """Immutable mapping built from an iterable of (key, bytes) pairs."""

    def __init__(self, entries: Iterable[Tuple[str, bytes]]) -> None:
        self._entries: Dict[str, bytes] = {}
        for key, value in entries:
            if not isinstance(key, str) or not key:
                raise ValueError("content key must be a non-empty string")
            if not isinstance(value, (bytes, bytearray)):
                raise TypeError("content value must be bytes")
            self._entries[key] = bytes(value)

    def get(self, key: str) -> Optional[bytes]:
        return self._entries.get(key)

    def keys(self) -> Tuple[str, ...]:
        return tuple(sorted(self._entries))


class MemoryContentPack:
    """Mutable in-memory content pack for tests and dynamic adapters."""

    def __init__(self) -> None:
        self._entries: Dict[str, bytes] = {}

    def put(self, key: str, value: bytes) -> None:
        if not isinstance(key, str) or not key:
            raise ValueError("content key must be a non-empty string")
        if not isinstance(value, (bytes, bytearray)):
            raise TypeError("content value must be bytes")
        self._entries[key] = bytes(value)

    def get(self, key: str) -> Optional[bytes]:
        return self._entries.get(key)

    def keys(self) -> Tuple[str, ...]:
        return tuple(sorted(self._entries))
