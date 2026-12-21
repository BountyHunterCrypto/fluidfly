# SPDX-License-Identifier: Apache-2.0
"""Input port: external events are polled by adapters and recorded to a tape."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, Sequence, runtime_checkable

from core.record import InputTape

__all__ = ["InputEvent", "InputSource", "NullInput", "ScriptedInput", "TapeInput"]


@dataclass(frozen=True)
class InputEvent:
    """One external input event. ``tick`` is the tick at which it applies."""

    tick: int
    kind: str
    data: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.tick, int) or isinstance(self.tick, bool) or self.tick < 0:
            raise ValueError("tick must be a non-negative integer")
        if not isinstance(self.kind, str) or not self.kind:
            raise ValueError("kind must be a non-empty string")
        if not isinstance(self.data, dict):
            raise TypeError("data must be a dict")


@runtime_checkable
class InputSource(Protocol):
    """Polling input source; returns one event at a time or None when drained."""

    def poll(self) -> Optional[InputEvent]:
        """Return the next queued input event, or None."""
        ...


class NullInput:
    """No external input."""

    def poll(self) -> Optional[InputEvent]:
        return None


class ScriptedInput:
    """Deterministic in-memory event queue (tests, demos, scenarios)."""

    def __init__(self, events: Sequence[InputEvent] = ()) -> None:
        self._events: List[InputEvent] = list(events)

    def push(self, event: InputEvent) -> None:
        if not isinstance(event, InputEvent):
            raise TypeError("push expects an InputEvent")
        self._events.append(event)

    def poll(self) -> Optional[InputEvent]:
        return self._events.pop(0) if self._events else None

    @property
    def remaining(self) -> int:
        return len(self._events)


class TapeInput:
    """Replay an :class:`core.record.InputTape` through the Input port."""

    def __init__(self, tape: InputTape) -> None:
        if not isinstance(tape, InputTape):
            raise TypeError("tape must be an InputTape")
        self.tape = tape
        self._index = 0
        self._entries = list(tape.entries)

    def poll(self) -> Optional[InputEvent]:
        if self._index >= len(self._entries):
            return None
        entry = self._entries[self._index]
        self._index += 1
        return InputEvent(tick=entry.tick, kind=entry.kind, data=dict(entry.data))

    def reset(self) -> None:
        self._index = 0

    @property
    def remaining(self) -> int:
        return len(self._entries) - self._index
