# SPDX-License-Identifier: Apache-2.0
"""Power plugin (Gate 6): five power tracks, each with a counter and a hard
counter that disables the track when the counter reaches its threshold.

Optional plugin: core never imports this package.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Tuple

__all__ = ["POWER_TRACKS", "HARD_COUNTERS", "PowerTrack", "PowerSystem"]

POWER_TRACKS: Tuple[str, ...] = ("locomotion", "foraging", "defense", "social", "cognition")
HARD_COUNTERS: Dict[str, str] = {
    "locomotion": "entanglement",
    "foraging": "starvation",
    "defense": "predation",
    "social": "isolation",
    "cognition": "overload",
}


@dataclass
class PowerTrack:
    """One power track with a level and a hard-counter progress meter."""

    name: str
    counter_name: str
    level: int = 0
    counter: int = 0
    counter_threshold: int = 3

    def __post_init__(self) -> None:
        if self.level < 0 or self.counter < 0 or self.counter_threshold < 1:
            raise ValueError("level/counter must be >= 0 and threshold >= 1")

    @property
    def countered(self) -> bool:
        return self.counter >= self.counter_threshold

    @property
    def effective_level(self) -> int:
        return 0 if self.countered else self.level

    def increment(self, amount: int = 1) -> int:
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise ValueError("amount must be a non-negative integer")
        self.level += amount
        return self.level

    def apply_counter(self, amount: int = 1) -> int:
        if not isinstance(amount, int) or isinstance(amount, bool) or amount < 0:
            raise ValueError("amount must be a non-negative integer")
        self.counter += amount
        return self.counter

    def clear_counter(self) -> None:
        self.counter = 0

    def to_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "counter_name": self.counter_name, "level": self.level,
                "counter": self.counter, "counter_threshold": self.counter_threshold,
                "countered": self.countered, "effective_level": self.effective_level}


class PowerSystem:
    """All five tracks with named hard counters."""

    def __init__(self, counter_threshold: int = 3):
        if not isinstance(counter_threshold, int) or isinstance(counter_threshold, bool) or counter_threshold < 1:
            raise ValueError("counter_threshold must be an integer >= 1")
        self.tracks = {name: PowerTrack(name, HARD_COUNTERS[name], counter_threshold=counter_threshold)
                       for name in POWER_TRACKS}

    def track(self, name: str) -> PowerTrack:
        if name not in self.tracks:
            raise KeyError(f"unknown power track {name!r}; expected one of {POWER_TRACKS}")
        return self.tracks[name]

    def increment(self, name: str, amount: int = 1) -> int:
        return self.track(name).increment(amount)

    def apply_counter(self, name: str, amount: int = 1) -> int:
        return self.track(name).apply_counter(amount)

    def effective_level(self, name: str) -> int:
        return self.track(name).effective_level

    def is_countered(self, name: str) -> bool:
        return self.track(name).countered

    def state_dict(self) -> Dict[str, Any]:
        return {"tracks": {name: self.tracks[name].to_dict() for name in POWER_TRACKS}}
