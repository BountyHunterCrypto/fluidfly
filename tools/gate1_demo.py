#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gate 1 proof: two seed-42 empty-grid runs produce byte-identical event logs.

This tool lives outside core and may use wall-clock time for its benchmark. Core
never imports it.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.config import load_config  # noqa: E402
from core.sim import Engine  # noqa: E402


def run_once(cfg, ticks: int) -> Engine:
    engine = Engine(cfg)
    engine.run(ticks)
    return engine


def main() -> int:
    cfg = load_config(ROOT / "params" / "fluidfly-1.0.json")
    ticks = cfg.time.max_ticks

    t0 = time.perf_counter()
    a = run_once(cfg, ticks)
    t1 = time.perf_counter()
    b = run_once(cfg, ticks)
    t2 = time.perf_counter()

    a_bytes = a.events.to_bytes()
    b_bytes = b.events.to_bytes()
    same_log = a_bytes == b_bytes
    same_state = a.state_hash() == b.state_hash()
    same_log_hash = a.log_hash() == b.log_hash()

    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    (artifacts / "gate1_run_a.jsonl").write_bytes(a_bytes)
    (artifacts / "gate1_run_b.jsonl").write_bytes(b_bytes)

    print("FLUIDFLY determinism demo (rest LBM grid, seed %d, %d ticks)" % (cfg.seed, ticks))
    print("  event bytes:        %d" % len(a_bytes))
    print("  events:             %d" % len(a.events))
    print("  log sha256 (run a): %s" % a.log_hash())
    print("  log sha256 (run b): %s" % b.log_hash())
    print("  state sha256 (a/b): %s / %s" % (a.state_hash()[:16], b.state_hash()[:16]))
    print("  byte-identical log: %s" % same_log)
    print("  identical state:    %s" % same_state)
    print("  identical log hash: %s" % same_log_hash)
    print("  timing:             run a %.4fs, run b %.4fs" % (t1 - t0, t2 - t1))
    print("  throughput:         %.0f ticks/sec" % (ticks / max(t2 - t1, 1e-9)))

    if not (same_log and same_state and same_log_hash):
        print("GATE 1 FAILED: determinism mismatch", file=sys.stderr)
        return 1
    print("GATE 1 OK: determinism proof passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
