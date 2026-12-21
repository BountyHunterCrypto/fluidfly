# SPDX-License-Identifier: Apache-2.0
"""Shared adapter helpers. Adapters depend on ports and core public types only."""
from __future__ import annotations

import dataclasses
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple

from core.config import Config, load_config
from core.sim import Engine
from ports.renderer import Frame

__all__ = [
    "ROOT", "load_adapter_config", "closed_loop_config", "build_frame",
    "frame_to_dict", "event_line", "run_ticks",
]

ROOT = Path(__file__).resolve().parent.parent


def load_adapter_config(path: str | Path, *, ticks: int | None = None,
                        closed_loop: bool = False) -> Config:
    """Load a validated config, optionally enabling the Gate 3 closed loop."""
    cfg = load_config(path)
    if closed_loop:
        cfg = closed_loop_config(cfg)
    if ticks is not None:
        if not isinstance(ticks, int) or isinstance(ticks, bool) or ticks < 0:
            raise ValueError("ticks must be a non-negative integer")
        cfg = dataclasses.replace(cfg, time=dataclasses.replace(cfg.time, max_ticks=ticks))
    return cfg


def closed_loop_config(base: Config) -> Config:
    """Enable a small deterministic Gate 3 loop on top of a validated config."""
    return dataclasses.replace(
        base,
        agents=dataclasses.replace(base.agents, enabled=True, count=8),
        brain=dataclasses.replace(base.brain, enabled=True, backend="surrogate",
                                  n_neurons=32, kc_cells=32, kc_k=4),
        coupling=dataclasses.replace(base.coupling, enabled=True, bridge="linear",
                                     force_scale=0.0001, max_force=0.00025),
        scalar=dataclasses.replace(base.scalar, enabled=True),
    )


def event_line(event: Any) -> str:
    """Format one event as a compact ``tNNNNN kind`` log line."""
    return f"t{event.tick:05d} {event.kind}"


def _slice_2d(values: List[float], nx: int, ny: int) -> Tuple[Tuple[float, ...], ...]:
    return tuple(tuple(float(values[y * nx + x]) for x in range(nx)) for y in range(ny))


def build_frame(engine: Engine, *, log_tail: int = 6) -> Frame:
    """Build a presentation Frame from engine state (never called inside a tick)."""
    field = engine.field
    nx, ny, nz = field.nx, field.ny, field.nz
    density = _slice_2d(field.rho, nx, ny)
    speed_flat = [math.sqrt(field.ux[i] ** 2 + field.uy[i] ** 2 + field.uz[i] ** 2)
                  for i in range(nx * ny)]
    speed = _slice_2d(speed_flat, nx, ny)
    nu = field.viscosity_m2_s()
    u_max = field.max_speed_lattice * field.dx_m / field.dt_s
    length = nx * field.dx_m
    reynolds = (u_max * length / nu) if nu > 0.0 else 0.0
    reward_total = math.fsum(float(ev.data.get("reward", 0.0))
                             for ev in engine.events.events if ev.kind == "delivery")
    metrics = {
        "cfl": float(field.max_speed_lattice),
        "mass_drift": float(abs(field.mass - engine.mass_reference)),
        "pressure_residual": float(field.pressure_residual),
        "max_speed_m_s": float(u_max),
        "q_max_s2": float(field.q_max_s2),
        "cores": float(len(engine.last_cores)),
        "nu_m2_s": float(nu),
        "reynolds": float(reynolds),
        "reward_total": float(reward_total),
    }
    events = tuple(event_line(ev) for ev in engine.events.events[-log_tail:])
    return Frame(
        tick=engine.tick, time_s=engine.tick * field.dt_s,
        grid_dims=(nx, ny, nz), density=density, speed=speed,
        metrics=metrics, events=events,
    )


def frame_to_dict(frame: Frame) -> Dict[str, Any]:
    """Convert a presentation Frame into JSON-serializable primitives."""
    return {
        "tick": frame.tick, "time_s": frame.time_s, "grid_dims": list(frame.grid_dims),
        "density": [list(row) for row in frame.density],
        "speed": [list(row) for row in frame.speed],
        "metrics": dict(frame.metrics), "events": list(frame.events),
    }


def run_ticks(engine: Engine, ticks: int, on_tick=None) -> None:
    """Step the engine ``ticks`` times, invoking ``on_tick(engine)`` after each step."""
    for _ in range(ticks):
        engine.step()
        if on_tick is not None:
            on_tick(engine)
