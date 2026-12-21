#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Tracer-step throughput benchmark (GATES Q4).

Reports tracer-steps/sec on a single core. Pure Python is not expected to reach
the 1e6 floor; BENCH.md records the measured number and the gap honestly.
"""
from __future__ import annotations

import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.agents import TracerSystem  # noqa: E402
from core.field import LBMField  # noqa: E402
from core.math import derive_stream  # noqa: E402


def main() -> int:
    field = LBMField(6, 6, 6, 1.0, 0.05, 0.62)
    count, ticks = 1000, 50
    tracers = TracerSystem(count, (6.0, 6.0, 6.0), derive_stream(42, "agents"))
    rng = derive_stream(42, "bench")
    t0 = time.perf_counter()
    for _ in range(ticks):
        tracers.step(field, 0.05, 0.01, rng)
    elapsed = time.perf_counter() - t0
    rate = count * ticks / elapsed
    print(f"tracer-steps/sec: {rate:,.0f} ({count} tracers x {ticks} ticks in {elapsed:.3f}s)")
    print(f"python: {platform.python_version()}  platform: {platform.platform()}")
    print(f"Q4 floor 1,000,000: {'PASS' if rate >= 1_000_000 else 'BELOW FLOOR (pure Python)'}")
    return 0 if rate >= 1_000_000 else 1


if __name__ == "__main__":
    raise SystemExit(main())
