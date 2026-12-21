# SPDX-License-Identifier: Apache-2.0
"""Timestamped input tape (Gate 4, D3).

Every external input is recorded as a canonical JSONL entry::

    {"data":{...},"kind":"set_tau","seq":0,"tick":10}

Entries are ordered by non-decreasing tick and sequence. Replaying a tape in a
fresh engine with the same config must reproduce the event log byte for byte.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

__all__ = ["TapeError", "TapeEntry", "InputTape"]


class TapeError(ValueError):
    """Typed input-tape format or ordering error."""


@dataclass(frozen=True)
class TapeEntry:
    """One recorded external input scheduled for a tick."""

    seq: int
    tick: int
    kind: str
    data: Dict[str, Any] = field(default_factory=dict)


def _check_json(value: Any, path: str) -> None:
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise TapeError(f"tape data {path}: non-finite float is not allowed")
    elif isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str):
                raise TapeError(f"tape data {path}: keys must be strings")
            _check_json(v, f"{path}.{k}")
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _check_json(v, f"{path}[{i}]")


class InputTape:
    """Append-only ordered input tape with canonical serialization."""

    def __init__(self) -> None:
        self._entries: List[TapeEntry] = []
        self._cursor = 0

    def append(self, tick: int, kind: str, data: Mapping[str, Any] | None = None) -> TapeEntry:
        """Append an input scheduled for ``tick``; ticks must be non-decreasing."""
        if not isinstance(tick, int) or isinstance(tick, bool) or tick < 0:
            raise TapeError("tick must be a non-negative integer")
        if not isinstance(kind, str) or not kind:
            raise TapeError("kind must be a non-empty string")
        if data is not None and not isinstance(data, Mapping):
            raise TapeError("data must be a mapping or None")
        payload = dict(data) if data is not None else {}
        _check_json(payload, "data")
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        if self._entries and tick < self._entries[-1].tick:
            raise TapeError("tape entries must be appended in non-decreasing tick order")
        entry = TapeEntry(seq=len(self._entries), tick=tick, kind=kind, data=payload)
        self._entries.append(entry)
        return entry

    @property
    def entries(self) -> Tuple[TapeEntry, ...]:
        """Return an immutable snapshot of recorded tape entries."""
        return tuple(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def entries_for_tick(self, tick: int) -> List[TapeEntry]:
        """Return entries scheduled for ``tick`` and advance the replay cursor."""
        out: List[TapeEntry] = []
        while self._cursor < len(self._entries):
            entry = self._entries[self._cursor]
            if entry.tick < tick:
                raise TapeError(f"replay missed input seq {entry.seq} scheduled for tick {entry.tick}")
            if entry.tick > tick:
                break
            out.append(entry)
            self._cursor += 1
        return out

    def reset_cursor(self) -> None:
        """Rewind the replay cursor so the tape can be replayed again."""
        self._cursor = 0

    def to_bytes(self) -> bytes:
        """Canonical JSONL bytes (sorted keys, compact separators, LF)."""
        lines = []
        for ev in self._entries:
            obj = {"data": ev.data, "kind": ev.kind, "seq": ev.seq, "tick": ev.tick}
            lines.append(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=True, allow_nan=False))
        return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")

    def sha256_hex(self) -> str:
        """SHA-256 of the canonical JSONL tape bytes."""
        return hashlib.sha256(self.to_bytes()).hexdigest()

    def write(self, path) -> None:
        """Write canonical JSONL tape bytes to ``path``."""
        Path(path).write_bytes(self.to_bytes())

    @classmethod
    def from_bytes(cls, data: bytes) -> "InputTape":
        """Parse canonical JSONL tape bytes, validating keys, order, and sequence."""
        tape = cls()
        text = data.decode("utf-8")
        for line_no, line in enumerate(text.splitlines(), start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise TapeError(f"tape line {line_no}: invalid JSON: {exc}") from exc
            if not isinstance(obj, dict) or set(obj) != {"data", "kind", "seq", "tick"}:
                raise TapeError(f"tape line {line_no}: expected keys data/kind/seq/tick")
            if obj["seq"] != len(tape):
                raise TapeError(f"tape line {line_no}: expected seq {len(tape)}, got {obj['seq']}")
            tape.append(obj["tick"], obj["kind"], obj["data"])
        return tape

    @classmethod
    def from_file(cls, path) -> "InputTape":
        """Read and parse a canonical JSONL tape file."""
        return cls.from_bytes(Path(path).read_bytes())
