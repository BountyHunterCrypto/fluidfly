# SPDX-License-Identifier: Apache-2.0
"""Notebook adapter (fifth adapter): renders frames as Markdown for notebooks.

It uses only ports.renderer.Frame / ports.conformance and core public APIs, and
serves as the worked example for docs/ADAPTERS.md (A7).
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path
from typing import List, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.common import build_frame, load_adapter_config  # noqa: E402
from core.sim import Engine  # noqa: E402
from ports.renderer import Frame  # noqa: E402

DEFAULT_CONFIG = ROOT / "params" / "fluidfly-1.0.json"
_RAMP = " .:-=+*#%@"


class MarkdownRenderer:
    """Renderer that emits a Markdown block with heatmap, metrics, and log."""

    def __init__(self, width: int = 32, height: int = 10) -> None:
        self.width = int(width)
        self.height = int(height)
        self._count = 0
        self.last_output = ""

    def render(self, frame: Frame) -> None:
        if not isinstance(frame, Frame):
            raise TypeError("render expects a Frame")
        rows = len(frame.density)
        cols = len(frame.density[0]) if rows else 0
        flat = [v for row in frame.density for v in row]
        lo, hi = (min(flat), max(flat)) if flat else (0.0, 1.0)
        lines = [f"### FLUIDFLY tick {frame.tick} (t={frame.time_s:.3f}s)", "", "```"]
        for r in range(self.height):
            src = frame.density[min(rows - 1, (r * rows) // self.height)] if rows else ()
            line = []
            for c in range(self.width):
                v = float(src[min(cols - 1, (c * cols) // self.width)]) if cols else 0.0
                t = (v - lo) / (hi - lo) if hi > lo else 0.0
                line.append(_RAMP[int(max(0.0, min(1.0, t)) * (len(_RAMP) - 1))])
            lines.append("".join(line))
        lines.append("```")
        lines.append("")
        lines.append("| metric | value |")
        lines.append("|---|---:|")
        for key, value in sorted(frame.metrics.items()):
            lines.append(f"| {key} | {value:.6g} |")
        if frame.events:
            lines.append("")
            lines.append("**Events:** " + ", ".join(f"`{e}`" for e in frame.events))
        self.last_output = "\n".join(lines) + "\n"
        self._count += 1

    def frames_rendered(self) -> int:
        return self._count


def run_notebook(config_path: str | Path = DEFAULT_CONFIG, *, ticks: int = 50,
                 closed_loop: bool = False) -> str:
    """Run the engine and return Markdown-rendered output from the final frame."""
    cfg = load_adapter_config(config_path, ticks=ticks, closed_loop=closed_loop)
    engine = Engine(cfg)
    engine.run()
    renderer = MarkdownRenderer()
    renderer.render(build_frame(engine))
    return renderer.last_output


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments, run the notebook adapter, and print Markdown."""
    p = argparse.ArgumentParser(prog="fluidfly-notebook", description="FLUIDFLY notebook/Markdown adapter")
    p.add_argument("--config", default=str(DEFAULT_CONFIG))
    p.add_argument("--ticks", type=int, default=50)
    p.add_argument("--closed-loop", action="store_true")
    args = p.parse_args(argv)
    print(run_notebook(args.config, ticks=args.ticks, closed_loop=args.closed_loop))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
