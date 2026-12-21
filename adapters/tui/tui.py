# SPDX-License-Identifier: Apache-2.0
"""Terminal UI adapter (front-end b): field heatmap + metrics/log pane."""
from __future__ import annotations

import argparse
import io
import sys
import time
from pathlib import Path
from typing import Optional, Sequence, TextIO

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.common import build_frame, load_adapter_config  # noqa: E402
from core.sim import Engine  # noqa: E402
from ports.renderer import TextRenderer  # noqa: E402

DEFAULT_CONFIG = ROOT / "params" / "fluidfly-1.0.json"


def render_screen(engine: Engine, *, width: int = 48, height: int = 12,
                  log_tail: int = 6) -> str:
    """Render one frame to a string (pure, testable, no terminal writes)."""
    buf = io.StringIO()
    renderer = TextRenderer(width=width, height=height, stream=buf)
    renderer.render(build_frame(engine, log_tail=log_tail))
    return buf.getvalue()


def run_tui(config_path: str | Path = DEFAULT_CONFIG, *, ticks: int = 200,
            every: int = 10, animate: bool = False, closed_loop: bool = False,
            stream: Optional[TextIO] = None, delay_s: float = 0.0) -> int:
    """Run the terminal UI; returns 0 on success or 2/3/5 on setup/sim/usage error."""
    stream = stream if stream is not None else sys.stdout
    try:
        cfg = load_adapter_config(config_path, ticks=ticks, closed_loop=closed_loop)
        engine = Engine(cfg)
    except Exception as exc:
        print(f"config/setup error: {exc}", file=sys.stderr)
        return 2
    if every < 1:
        print("usage error: --every must be >= 1", file=sys.stderr)
        return 5
    last = ""
    try:
        for i in range(ticks):
            engine.step()
            if (i + 1) % every == 0 or i == ticks - 1:
                screen = render_screen(engine)
                last = screen
                if animate:
                    stream.write("\x1b[2J\x1b[H")
                stream.write(screen)
                stream.flush()
                if delay_s > 0.0 and i != ticks - 1:
                    time.sleep(delay_s)
    except Exception as exc:
        print(f"simulation error: {exc}", file=sys.stderr)
        return 3
    return 0 if last else 0


def build_parser() -> argparse.ArgumentParser:
    """Build the TUI adapter CLI parser."""
    p = argparse.ArgumentParser(prog="fluidfly-tui", description="FLUIDFLY terminal UI")
    p.add_argument("--config", default=str(DEFAULT_CONFIG))
    p.add_argument("--ticks", type=int, default=200)
    p.add_argument("--every", type=int, default=10)
    p.add_argument("--animate", action="store_true")
    p.add_argument("--delay", type=float, default=0.0)
    p.add_argument("--closed-loop", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments and run the TUI adapter."""
    args = build_parser().parse_args(argv)
    return run_tui(args.config, ticks=args.ticks, every=args.every, animate=args.animate,
                   closed_loop=args.closed_loop, delay_s=args.delay)


if __name__ == "__main__":
    raise SystemExit(main())
