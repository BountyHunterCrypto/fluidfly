# SPDX-License-Identifier: Apache-2.0
"""Renderer port: frames are small immutable snapshots; adapters present them.

Core never calls a renderer inside a tick. A Frame is built by an adapter from
engine state after a tick and handed to a Renderer implementation.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Protocol, Sequence, TextIO, Tuple, runtime_checkable

__all__ = ["Frame", "Renderer", "NullRenderer", "TextRenderer", "CanvasRenderer"]


@dataclass(frozen=True)
class Frame:
    """Presentation snapshot. Density/speed are 2D slices (rows = y, cols = x)."""

    tick: int
    time_s: float
    grid_dims: Tuple[int, int, int]
    density: Tuple[Tuple[float, ...], ...]
    speed: Tuple[Tuple[float, ...], ...]
    metrics: Dict[str, float] = field(default_factory=dict)
    events: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.tick, int) or isinstance(self.tick, bool) or self.tick < 0:
            raise ValueError("tick must be a non-negative integer")
        if len(self.grid_dims) != 3 or any(int(v) < 1 for v in self.grid_dims):
            raise ValueError("grid_dims must be three positive integers")


@runtime_checkable
class Renderer(Protocol):
    """Presentation contract. Implementations live outside core."""

    def render(self, frame: Frame) -> None:
        ...

    def frames_rendered(self) -> int:
        ...


class NullRenderer:
    """Headless renderer: counts frames and discards them."""

    def __init__(self) -> None:
        self._count = 0

    def render(self, frame: Frame) -> None:
        if not isinstance(frame, Frame):
            raise TypeError("render expects a Frame")
        self._count += 1

    def frames_rendered(self) -> int:
        return self._count


_RAMP = " .:-=+*#%@"


def _heat_char(value: float, lo: float, hi: float) -> str:
    if hi <= lo:
        return _RAMP[0]
    t = (value - lo) / (hi - lo)
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    idx = int(t * (len(_RAMP) - 1))
    return _RAMP[idx]


class TextRenderer:
    """ASCII heatmap + metric/log pane for terminal and TUI adapters."""

    def __init__(self, width: int = 48, height: int = 12, stream: Optional[TextIO] = None) -> None:
        if width < 4 or height < 2:
            raise ValueError("width >= 4 and height >= 2 required")
        self.width = int(width)
        self.height = int(height)
        self.stream = stream
        self._count = 0
        self.last_output = ""

    def _slice_grid(self, grid: Sequence[Sequence[float]]) -> List[List[float]]:
        rows = len(grid)
        cols = len(grid[0]) if rows else 0
        if rows == 0 or cols == 0:
            return [[0.0] * self.width for _ in range(self.height)]
        out: List[List[float]] = []
        for r in range(self.height):
            src_r = grid[min(rows - 1, (r * rows) // self.height)]
            row: List[float] = []
            for c in range(self.width):
                row.append(float(src_r[min(cols - 1, (c * cols) // self.width)]))
            out.append(row)
        return out

    def render(self, frame: Frame) -> None:
        if not isinstance(frame, Frame):
            raise TypeError("render expects a Frame")
        grid = self._slice_grid(frame.density)
        flat = [v for row in grid for v in row]
        lo = min(flat) if flat else 0.0
        hi = max(flat) if flat else 1.0
        lines = [f"FLUIDFLY tick {frame.tick}  t={frame.time_s:.3f}s  grid={frame.grid_dims}"]
        lines.extend("".join(_heat_char(v, lo, hi) for v in row) for row in grid)
        metric_items = sorted(frame.metrics.items())
        lines.append("metrics: " + "  ".join(f"{k}={v:.4g}" for k, v in metric_items[:8]))
        for line in frame.events[-4:]:
            lines.append(f"log: {line}")
        self.last_output = "\n".join(lines) + "\n"
        if self.stream is not None:
            self.stream.write(self.last_output)
            self.stream.flush()
        self._count += 1

    def frames_rendered(self) -> int:
        return self._count


class CanvasRenderer:
    """In-memory frame capture for web/canvas adapters and tests."""

    def __init__(self) -> None:
        self.frames: List[Frame] = []

    def render(self, frame: Frame) -> None:
        if not isinstance(frame, Frame):
            raise TypeError("render expects a Frame")
        self.frames.append(frame)

    def frames_rendered(self) -> int:
        return len(self.frames)

    def last_frame(self) -> Optional[Frame]:
        return self.frames[-1] if self.frames else None
