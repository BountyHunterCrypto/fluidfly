# SPDX-License-Identifier: Apache-2.0
"""In-process event bus backed by the canonical EventLog.

The bus is the only way core publishes events (tick diagnostics, rendezvous
candidates, snapshots, replay markers). Listeners are synchronous observers and
must not mutate simulation state or the event log; their return values are
ignored. Ordering is deterministic: events are appended to the log in publish
order before listeners run.
"""
from __future__ import annotations

from typing import Callable, List, Mapping, Any

from core.record import Event, EventLog

__all__ = ["EventBus"]

Listener = Callable[[Event], None]


class EventBus:
    """Deterministic publish/subscribe facade over an :class:`EventLog`."""

    def __init__(self, log: EventLog):
        self.log = log
        self._listeners: List[Listener] = []

    def subscribe(self, listener: Listener) -> None:
        """Register a listener; listeners are invoked in subscription order."""
        if not callable(listener):
            raise TypeError("listener must be callable")
        self._listeners.append(listener)

    def unsubscribe(self, listener: Listener) -> None:
        """Remove a previously registered listener."""
        self._listeners.remove(listener)

    def publish(self, tick: int, kind: str, data: Mapping[str, Any] | None = None) -> Event:
        """Append an event to the log, then notify listeners in order."""
        event = self.log.append(tick, kind, data)
        for listener in tuple(self._listeners):
            listener(event)
        return event
