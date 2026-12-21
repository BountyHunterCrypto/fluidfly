# SPDX-License-Identifier: Apache-2.0
"""Storage port: small key/value stores for adapter-owned state.

Keys are relative paths; absolute paths and ``..`` components are rejected.
"""
from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Dict, Optional, Protocol, runtime_checkable

__all__ = ["Storage", "MemoryStorage", "FileStorage", "StorageError"]


class StorageError(ValueError):
    """Typed storage key or I/O error."""


@runtime_checkable
class Storage(Protocol):
    """Key/value byte store with relative-key safety rules."""

    def put(self, key: str, data: bytes) -> None:
        """Store ``data`` under the relative key ``key``."""
        ...

    def get(self, key: str) -> Optional[bytes]:
        """Return stored bytes for ``key``, or None when absent."""
        ...


def _validate_key(key: str) -> str:
    if not isinstance(key, str) or not key:
        raise StorageError("storage key must be a non-empty string")
    if key.startswith("/") or key.startswith("\\") or (len(key) > 1 and key[1] == ":"):
        raise StorageError(f"storage key must be relative: {key!r}")
    parts = PurePosixPath(key.replace("\\", "/")).parts
    if any(part in ("..", "") for part in parts):
        raise StorageError(f"storage key escapes root: {key!r}")
    return "/".join(parts)


class MemoryStorage:
    """In-memory key/value store."""

    def __init__(self) -> None:
        self._data: Dict[str, bytes] = {}

    def put(self, key: str, data: bytes) -> None:
        norm = _validate_key(key)
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("storage data must be bytes")
        self._data[norm] = bytes(data)

    def get(self, key: str) -> Optional[bytes]:
        return self._data.get(_validate_key(key))

    def keys(self) -> tuple:
        return tuple(sorted(self._data))


class FileStorage:
    """Directory-backed key/value store with path-escape protection."""

    def __init__(self, root) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        norm = _validate_key(key)
        return self.root.joinpath(*norm.split("/"))

    def put(self, key: str, data: bytes) -> None:
        if not isinstance(data, (bytes, bytearray)):
            raise TypeError("storage data must be bytes")
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(bytes(data))

    def get(self, key: str) -> Optional[bytes]:
        path = self._path(key)
        if not path.exists():
            return None
        return path.read_bytes()
