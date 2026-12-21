# SPDX-License-Identifier: Apache-2.0
"""Headless scenario runner adapter (front-end a).

Loads a config, optionally replays an input tape, runs the engine, writes the
canonical event log and optional snapshot, prints a metrics table, and exits by
status code. No renderer or display dependency.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.common import build_frame, load_adapter_config  # noqa: E402
from core.record import InputTape, SnapshotStore  # noqa: E402
from core.sim import Engine  # noqa: E402

DEFAULT_CONFIG = ROOT / "params" / "fluidfly-1.0.json"


def run_headless(config_path: str | Path = DEFAULT_CONFIG, *, ticks: Optional[int] = None,
                 out: Optional[str | Path] = None, tape: Optional[str | Path] = None,
                 snapshot_dir: Optional[str | Path] = None, closed_loop: bool = False,
                 quiet: bool = False) -> int:
    """Run a headless scenario; returns 0 on success or 2/3/4 on config/sim/I/O error."""
    try:
        cfg = load_adapter_config(config_path, ticks=ticks, closed_loop=closed_loop)
    except Exception as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 2
    try:
        replay_tape = InputTape.from_file(tape) if tape else None
        engine = Engine(cfg, tape=replay_tape)
    except Exception as exc:
        print(f"tape/setup error: {exc}", file=sys.stderr)
        return 2
    try:
        engine.run()
    except Exception as exc:
        print(f"simulation error: {exc}", file=sys.stderr)
        return 3

    if out is not None:
        try:
            path = Path(out)
            path.parent.mkdir(parents=True, exist_ok=True)
            engine.events.write(path)
        except OSError as exc:
            print(f"I/O error writing event log: {exc}", file=sys.stderr)
            return 4
    if snapshot_dir is not None:
        try:
            SnapshotStore(snapshot_dir).write(engine)
        except Exception as exc:
            print(f"snapshot error: {exc}", file=sys.stderr)
            return 4

    frame = build_frame(engine)
    m = frame.metrics
    lines = [
        "FLUIDFLY headless scenario runner",
        f"  config:           {config_path}",
        f"  ticks:            {engine.tick}",
        f"  events:           {len(engine.events)}",
        f"  event_log_sha256: {engine.log_hash()}",
        f"  state_sha256:     {engine.state_hash()[:16]}",
        f"  cfl:              {m['cfl']:.6f}",
        f"  mass_drift:       {m['mass_drift']:.3e}",
        f"  reynolds:         {m['reynolds']:.6f}",
        f"  nu_m2_s:          {m['nu_m2_s']:.6e}",
        f"  cores_last_tick:  {int(m['cores'])}",
        f"  reward_total:     {m['reward_total']:.3f}",
    ]
    if out is not None:
        lines.append(f"  event_log:        {out}")
    if snapshot_dir is not None:
        lines.append(f"  snapshot_dir:     {snapshot_dir}")
    if not quiet:
        print("\n".join(lines))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the headless adapter CLI parser."""
    p = argparse.ArgumentParser(prog="fluidfly-headless", description="FLUIDFLY headless scenario runner")
    p.add_argument("--config", default=str(DEFAULT_CONFIG))
    p.add_argument("--ticks", type=int, default=None)
    p.add_argument("--out", default=None, help="write canonical event log here")
    p.add_argument("--tape", default=None, help="replay an InputTape JSONL file")
    p.add_argument("--snapshot-dir", default=None, help="write a content-addressed snapshot here")
    p.add_argument("--closed-loop", action="store_true", help="enable the Gate 3 closed loop")
    p.add_argument("--quiet", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments and run the headless scenario."""
    args = build_parser().parse_args(argv)
    return run_headless(args.config, ticks=args.ticks, out=args.out, tape=args.tape,
                        snapshot_dir=args.snapshot_dir, closed_loop=args.closed_loop,
                        quiet=args.quiet)


if __name__ == "__main__":
    raise SystemExit(main())
