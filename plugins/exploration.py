# SPDX-License-Identifier: Apache-2.0
"""Curiosity/exploration plugin (Gate 6): novelty-driven movement with no
hardcoded waypoints.

Optional plugin: core never imports this package.
"""
from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Sequence, Tuple

__all__ = ["NoveltyExplorer"]


class NoveltyExplorer:
    """Visit-count novelty memory and weighted neighbor choice."""

    def __init__(self, width: int, height: int):
        if not isinstance(width, int) or isinstance(width, bool) or width < 1:
            raise ValueError("width must be an integer >= 1")
        if not isinstance(height, int) or isinstance(height, bool) or height < 1:
            raise ValueError("height must be an integer >= 1")
        self.width = width
        self.height = height
        self.visits: List[int] = [0] * (width * height)

    def _idx(self, x: int, y: int) -> int:
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError("cell out of bounds")
        return y * self.width + x

    def observe(self, x: int, y: int) -> int:
        idx = self._idx(x, y)
        self.visits[idx] += 1
        return self.visits[idx]

    def visits_at(self, x: int, y: int) -> int:
        return self.visits[self._idx(x, y)]

    def novelty(self, x: int, y: int) -> float:
        """1.0 for an unvisited cell, decreasing as 1/(1+visits)."""
        return 1.0 / (1.0 + self.visits[self._idx(x, y)])

    def choose_neighbor(self, x: int, y: int, neighbors: Sequence[Tuple[int, int]], rng: Any,
                        temperature: float = 1.0) -> Tuple[int, int]:
        """Choose a neighbor weighted by novelty; no fixed waypoints."""
        if not neighbors:
            raise ValueError("neighbors must be non-empty")
        if not hasattr(rng, "next_f64"):
            raise TypeError("rng must provide next_f64()")
        if temperature <= 0.0 or not math.isfinite(float(temperature)):
            raise ValueError("temperature must be finite and > 0")
        weights = []
        for nx, ny in neighbors:
            nov = self.novelty(nx, ny)
            weights.append(math.exp(nov / float(temperature)))
        total = math.fsum(weights)
        draw = rng.next_f64() * total
        acc = 0.0
        for (nx, ny), weight in zip(neighbors, weights):
            acc += weight
            if draw <= acc:
                return (nx, ny)
        return tuple(neighbors[-1])

    def novelty_map(self) -> List[float]:
        return [1.0 / (1.0 + v) for v in self.visits]

    def state_dict(self) -> Dict[str, Any]:
        return {"width": self.width, "height": self.height, "visits": list(self.visits)}
