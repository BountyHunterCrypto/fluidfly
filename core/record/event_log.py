# SPDX-License-Identifier: Apache-2.0
"""Canonical, byte-deterministic event log.

Each event is one line of JSON with sorted keys and compact separators
(``fluidfly-eventlog-v1``). ``seq`` is a zero-based monotonic counter; ``tick``
is the integer simulation tick. Non-finite numbers are rejected at append time
so a log can never contain ``NaN``/``Infinity`` tokens.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Tuple

__all__ = ["Event", "EventLog"]


@dataclass(frozen=True)
class Event:
    """One immutable simulation event."""

    seq: int
    tick: int
    kind: str
    data: Dict[str, Any] = field(default_factory=dict)


def _check_json_value(value: Any, path: str) -> None:
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError(f"event data {path}: non-finite float is not allowed")
    elif isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str):
                raise TypeError(f"event data {path}: object keys must be strings")
            _check_json_value(v, f"{path}.{k}")
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _check_json_value(v, f"{path}[{i}]")


class EventLog:
    """Append-only ordered collection of canonical events."""

    def __init__(self) -> None:
        self._events: List[Event] = []

    def append(self, tick: int, kind: str, data: Mapping[str, Any] | None = None) -> Event:
        """Append an event and return it. Fails loud on bad types or non-finite floats."""
        if not isinstance(tick, int) or isinstance(tick, bool) or tick < 0:
            raise ValueError("tick must be a non-negative integer")
        if not isinstance(kind, str) or not kind:
            raise ValueError("kind must be a non-empty string")
        payload = dict(data) if data is not None else {}
        if not isinstance(data, (dict, type(None))):
            raise TypeError("data must be a mapping or None")
        _check_json_value(payload, "data")
        # Ensure the payload is JSON-serializable now (fail at the boundary).
        json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
        event = Event(seq=len(self._events), tick=tick, kind=kind, data=payload)
        self._events.append(event)
        return event

    @property
    def events(self) -> Tuple[Event, ...]:
        """Return an immutable view of all events."""
        return tuple(self._events)

    def __len__(self) -> int:
        return len(self._events)

    def __iter__(self) -> Iterator[Event]:
        return iter(self._events)

    def to_bytes(self) -> bytes:
        """Serialize to canonical JSONL bytes (UTF-8, LF line endings)."""
        lines = []
        for ev in self._events:
            obj = {"seq": ev.seq, "tick": ev.tick, "kind": ev.kind, "data": ev.data}
            lines.append(json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=True, allow_nan=False))
        if not lines:
            return b""
        return ("\n".join(lines) + "\n").encode("utf-8")

    def sha256_hex(self) -> str:
        """Return the SHA-256 hex digest of :meth:`to_bytes`."""
        return hashlib.sha256(self.to_bytes()).hexdigest()

    def write(self, path) -> None:
        """Write canonical event-log bytes to ``path``."""
        Path(path).write_bytes(self.to_bytes())
