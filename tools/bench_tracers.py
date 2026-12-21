#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Tracer-step throughput benchmark (GATES Q4).

Measures pure-Python core tracers and, when the optional native kernel is built
(`python scripts/build_fast_tracers.py`), the bit-identical ctypes accelerator
from plugins/native_tracers.py. Exits 0 if the best measured rate meets the
1,000,000 tracer-steps/sec single-core floor.
"""
from __future__ import annotations

import argparse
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

FLOOR = 1_000_000.0


def bench_python(count: int = 1000, ticks: int = 50):
    field = LBMField(6, 6, 6, 1.0, 0.05, 0.62)
    field.initialize_equilibrium(1.0, 0.05, 0.0, 0.0)
    tracers = TracerSystem(count, (1000.0, 1000.0, 1000.0), derive_stream(42, "agents"))
    rng = derive_stream(42, "bench")
    t0 = time.perf_counter()
    for _ in range(ticks):
        tracers.step(field, 0.05, 0.01, rng)
    elapsed = time.perf_counter() - t0
    return count * ticks / elapsed, elapsed


def bench_native(count: int = 10000, ticks: int = 200):
    from plugins.native_tracers import NativeTracerSystem, native_available
    if not native_available():
        return None
    field = LBMField(6, 6, 6, 1.0, 0.05, 0.62)
    field.initialize_equilibrium(1.0, 0.05, 0.0, 0.0)
    tracers = NativeTracerSystem(count, (6.0, 6.0, 6.0), derive_stream(42, "agents"))
    rng = derive_stream(42, "bench")
    t0 = time.perf_counter()
    for _ in range(ticks):
        tracers.step(field, 0.05, 0.01, rng)
    elapsed = time.perf_counter() - t0
    return count * ticks / elapsed, elapsed


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Tracer throughput benchmark (Q4 floor 1e6/s)")
    parser.add_argument("--no-native", action="store_true", help="measure pure Python only")
    args = parser.parse_args(argv)
    py_rate, py_elapsed = bench_python()
    print(f"pure Python core: {py_rate:,.0f} tracer-steps/sec "
          f"(1000 tracers x 50 ticks in {py_elapsed:.3f}s)")
    best = py_rate
    native = None if args.no_native else bench_native()
    if native is not None:
        nrate, nelapsed = native
        print(f"native plugin:    {nrate:,.0f} tracer-steps/sec "
              f"(10000 tracers x 200 ticks in {nelapsed:.4f}s)")
        best = max(best, nrate)
    else:
        print("native plugin:    not built (run python scripts/build_fast_tracers.py with a C compiler/ziglang)")
    print(f"python: {platform.python_version()}  platform: {platform.platform()}")
    ok = best >= FLOOR
    print(f"Q4 floor {FLOOR:,.0f}: {'PASS' if ok else 'BELOW FLOOR'} (best {best:,.0f}/s)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
