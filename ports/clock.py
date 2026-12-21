# SPDX-License-Identifier: Apache-2.0
"""Clock port: injected time for adapters; simulation logic never reads wall time."""
from __future__ import annotations

from typing import Protocol, runtime_checkable

__all__ = ["Clock", "FixedClock", "SteppingClock"]


@runtime_checkable
class Clock(Protocol):
    """Injected time source; adapters read it, simulation logic never does."""

    def now_s(self) -> float:
        """Return the current time in seconds."""
        ...


class FixedClock:
    """A clock frozen at one injected timestamp."""

    def __init__(self, now_s: float = 0.0) -> None:
        if not isinstance(now_s, (int, float)) or isinstance(now_s, bool) or now_s != now_s:
            raise ValueError("now_s must be a finite number")
        self._now = float(now_s)

    def now_s(self) -> float:
        return self._now


class SteppingClock:
    """A deterministic clock advanced explicitly by the caller."""

    def __init__(self, start_s: float = 0.0, step_s: float = 1.0) -> None:
        if not isinstance(step_s, (int, float)) or isinstance(step_s, bool) or step_s <= 0.0:
            raise ValueError("step_s must be > 0")
        self._now = float(start_s)
        self._step = float(step_s)

    def now_s(self) -> float:
        return self._now

    def advance(self) -> float:
        self._now += self._step
        return self._now

    @property
    def step_s(self) -> float:
        return self._step
