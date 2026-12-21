#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gate 3 demo: 60-second closed loop (tracers + surrogate brain + coupling)."""
from __future__ import annotations

import dataclasses
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.config import load_config  # noqa: E402
from core.sim import Engine  # noqa: E402


def build_config():
    base = load_config(ROOT / "params" / "fluidfly-1.0.json")
    return dataclasses.replace(
        base,
        agents=dataclasses.replace(base.agents, enabled=True, count=8),
        brain=dataclasses.replace(base.brain, enabled=True, backend="surrogate",
                                  n_neurons=32, kc_cells=32, kc_k=4),
        coupling=dataclasses.replace(base.coupling, enabled=True, bridge="linear",
                                     force_scale=0.0001, max_force=0.00025),
    )


def main() -> int:
    cfg = build_config()
    eng = Engine(cfg)
    ticks = int(round(60.0 / cfg.time.dt_s))  # 60 s closed loop
    t0 = time.perf_counter()
    eng.run(ticks)
    elapsed = time.perf_counter() - t0
    closed = [ev for ev in eng.events if ev.kind == "closed_loop"]
    last = closed[-1].data if closed else {}
    clamps = sum(1 for ev in eng.events if ev.kind == "force_clamped")
    metrics = {
        "ticks": ticks,
        "sim_seconds": round(ticks * cfg.time.dt_s, 3),
        "elapsed_seconds": round(elapsed, 3),
        "brain_steps": eng.brain.steps if eng.brain is not None else 0,
        "spikes_total": eng.brain.substrate.total_spikes if eng.brain is not None else 0,
        "last_actuator": [round(float(a), 4) for a in last.get("actuator", [])],
        "last_novelty": round(float(last.get("novelty", 0.0)), 4),
        "last_heading": [round(float(h), 4) for h in last.get("heading", [])],
        "agents": cfg.agents.count,
        "cfl": round(float(eng.diagnostics["cfl"]), 6),
        "mass_drift": eng.diagnostics["mass_drift"],
        "force_clamped_ticks": clamps,
        "closed_loop_events": len(closed),
    }
    print("FLUIDFLY Gate 3 closed-loop demo")
    for key, value in metrics.items():
        print(f"  {key}: {value}")
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    (artifacts / "gate3_demo.json").write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n",
                                               encoding="utf-8")
    if metrics["cfl"] > 1.0:
        print("GATE 3 FAILED: CFL exceeded 1.0", file=sys.stderr)
        return 1
    if metrics["brain_steps"] != 240 * int(round(ticks * cfg.time.dt_s)):
        print("GATE 3 FAILED: brain clock did not hold 240 Hz", file=sys.stderr)
        return 1
    print("GATE 3 OK: closed loop stable for 60 s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
