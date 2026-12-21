# SPDX-License-Identifier: Apache-2.0
"""Lagrangian tracer agents advected by the LBM field.

Kinematics (physical units, periodic domain)::

    x_{k+1} = x_k + u(x_k, t) * dt_s + sqrt(2 * D * dt_s) * N(0, 1)

``u(x_k, t)`` is sampled from the nearest lattice cell and converted with
``u_phys = u_lat * dx_m / dt_s``. Random increments come only from the caller's
``agents`` PCG64 stream; this module never touches another stream or the wall
clock. Trajectories are wrapped periodically inside the physical domain.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

from core.field import LBMField
from core.math import PCG64

__all__ = ["Tracer", "TracerSystem"]


@dataclass
class Tracer:
    """One massless tracer with position in metres (cell units are avoided)."""

    id: int
    x_m: float
    y_m: float
    z_m: float


class TracerSystem:
    """Deterministic population of Lagrangian tracers."""

    def __init__(self, count: int, bounds_m: Sequence[float], rng: PCG64):
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError("count must be an integer >= 0")
        if len(bounds_m) != 3 or any((not isinstance(v, (int, float)) or isinstance(v, bool)
                                      or not math.isfinite(float(v)) or v <= 0.0) for v in bounds_m):
            raise ValueError("bounds_m must be three finite numbers > 0")
        self.count = count
        self.bounds_m: Tuple[float, float, float] = tuple(float(v) for v in bounds_m)
        self.tracers: List[Tracer] = []
        for i in range(count):
            self.tracers.append(Tracer(i,
                                       rng.next_f64() * self.bounds_m[0],
                                       rng.next_f64() * self.bounds_m[1],
                                       rng.next_f64() * self.bounds_m[2]))
        self.last_mean_speed_m_s = 0.0
        self.last_spread_m = 0.0

    def _cell_velocity_m_s(self, field: LBMField, x_m: float, y_m: float, z_m: float):
        nx, ny, nz = field.nx, field.ny, field.nz
        ix = int(math.floor(x_m / field.dx_m)) % nx
        iy = int(math.floor(y_m / field.dx_m)) % ny
        iz = int(math.floor(z_m / field.dx_m)) % nz
        idx = ix + nx * (iy + ny * iz)
        scale = field.dx_m / field.dt_s
        return field.ux[idx] * scale, field.uy[idx] * scale, field.uz[idx] * scale

    def step(self, field: LBMField, dt_s: float, diffusion_m2_s: float, rng: PCG64) -> None:
        """Advance every tracer one tick using the field and ``agents`` stream."""
        if dt_s <= 0.0 or not math.isfinite(dt_s):
            raise ValueError("dt_s must be finite and > 0")
        if diffusion_m2_s < 0.0 or not math.isfinite(diffusion_m2_s):
            raise ValueError("diffusion_m2_s must be finite and >= 0")
        if not isinstance(field, LBMField):
            raise TypeError("field must be an LBMField")
        sigma = math.sqrt(2.0 * diffusion_m2_s * dt_s)
        lx, ly, lz = self.bounds_m
        speed_sum = 0.0
        for tr in self.tracers:
            ux, uy, uz = self._cell_velocity_m_s(field, tr.x_m, tr.y_m, tr.z_m)
            speed_sum += math.sqrt(ux * ux + uy * uy + uz * uz)
            tr.x_m = (tr.x_m + ux * dt_s + sigma * rng.next_gauss()) % lx
            tr.y_m = (tr.y_m + uy * dt_s + sigma * rng.next_gauss()) % ly
            tr.z_m = (tr.z_m + uz * dt_s + sigma * rng.next_gauss()) % lz
        self.last_mean_speed_m_s = speed_sum / self.count if self.count else 0.0
        self.last_spread_m = self.spread_m()

    def centroid_m(self) -> Tuple[float, float, float]:
        """Arithmetic mean position in metres (non-periodic mean, diagnostic)."""
        if not self.tracers:
            return (0.0, 0.0, 0.0)
        n = float(len(self.tracers))
        return (sum(t.x_m for t in self.tracers) / n,
                sum(t.y_m for t in self.tracers) / n,
                sum(t.z_m for t in self.tracers) / n)

    def spread_m(self) -> float:
        """RMS distance from the centroid in metres."""
        if not self.tracers:
            return 0.0
        cx, cy, cz = self.centroid_m()
        total = 0.0
        for t in self.tracers:
            dx, dy, dz = t.x_m - cx, t.y_m - cy, t.z_m - cz
            total += dx * dx + dy * dy + dz * dz
        return math.sqrt(total / len(self.tracers))

    def state_dict(self) -> List[List[float]]:
        """JSON-safe positions for snapshots/state hashing."""
        return [[t.x_m, t.y_m, t.z_m] for t in self.tracers]

    def restore(self, positions: Sequence[Sequence[float]]) -> None:
        """Restore positions from :meth:`state_dict` output."""
        if len(positions) != len(self.tracers):
            raise ValueError("position count does not match tracer population")
        for t, pos in zip(self.tracers, positions):
            if len(pos) != 3:
                raise ValueError("each tracer position must have three coordinates")
            t.x_m, t.y_m, t.z_m = (float(pos[0]), float(pos[1]), float(pos[2]))
