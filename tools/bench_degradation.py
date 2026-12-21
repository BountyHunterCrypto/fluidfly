#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""P9 degradation latency probe.

A tracer sits in a decaying Taylor-Green vortex. Higher viscosity (tau) damps
the flow faster, so the time for the tracer to reach a fixed displacement rises
with tau over the functional range. At extreme tau the vortex dies quickly but
the engine remains alive and mass-conserving.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.agents import TracerSystem  # noqa: E402
from core.field import LBMField  # noqa: E402
from core.math import derive_stream  # noqa: E402

# Tracer starts on a non-stagnation lattice cell (3, 3, 4) so tiny libm
# differences across platforms cannot trap it at zero velocity. The target
# displacement is well above one tick and well below the tau=0.8 maximum.
TARGET_M = 0.2
MAX_TICKS = 200
START_M = (3.0, 3.0, 4.0)


def vortex_field(n: int, tau: float) -> LBMField:
    field = LBMField(n, n, n, 1.0, 0.05, tau)
    amp = 0.05
    ux, uy = [], []
    for _z in range(n):
        for y in range(n):
            for x in range(n):
                ux.append(amp * math.sin(2 * math.pi * x / n) * math.cos(2 * math.pi * y / n))
                uy.append(-amp * math.cos(2 * math.pi * x / n) * math.sin(2 * math.pi * y / n))
    field.initialize_equilibrium(1.0, ux, uy, 0.0)
    return field


def latency_ticks(tau: float, n: int = 8) -> int | None:
    field = vortex_field(n, tau)
    tracers = TracerSystem(1, (n, n, n), derive_stream(42, "agents"))
    tracers.tracers[0].x_m, tracers.tracers[0].y_m, tracers.tracers[0].z_m = START_M
    rng = derive_stream(42, "bench")
    x0, y0 = tracers.tracers[0].x_m, tracers.tracers[0].y_m
    for tick in range(1, MAX_TICKS + 1):
        field.step(pressure_sweeps=0)
        tracers.step(field, 0.05, 0.0, rng)
        d = math.hypot(tracers.tracers[0].x_m - x0, tracers.tracers[0].y_m - y0)
        if d >= TARGET_M:
            return tick
    return None


def main() -> int:
    taus = (0.51, 0.55, 0.62, 0.8)
    rows = []
    for tau in taus:
        rows.append((tau, latency_ticks(tau)))
    print("FLUIDFLY P9 degradation latency probe (tracer displacement %.3f m in decaying vortex)" % TARGET_M)
    for tau, ticks in rows:
        print(f"  tau={tau:.2f}: latency={ticks} ticks")
    # Extreme degradation: simulation stays alive and mass-conserving.
    field = vortex_field(8, 2.0)
    mass0 = field.mass
    for _ in range(20):
        field.step(pressure_sweeps=0)
    alive = abs(field.mass - mass0) < 1e-9 and math.isfinite(field.kinetic_energy)
    print(f"  tau=2.00: alive={alive} kinetic_energy={field.kinetic_energy:.3e}")
    latencies = [ticks for _, ticks in rows]
    monotone = all(t is not None for t in latencies) and all(
        latencies[i] <= latencies[i + 1] for i in range(len(latencies) - 1))
    print(f"  latency non-decreasing over functional range: {monotone}")
    if not (monotone and alive):
        print("P9 FAILED", file=sys.stderr)
        return 1
    print("P9 OK: degradation raises latency while function persists")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
