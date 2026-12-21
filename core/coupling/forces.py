# SPDX-License-Identifier: Apache-2.0
"""Body-force assembly from descending readout, pressure, and vorticity.

Equation (lattice force units, periodic grid)::

    f = alpha * a_desc - beta * grad(p) + gamma * (omega x u)

where ``a_desc`` is the uniform descending actuator command scaled by
``force_scale``, ``grad(p)`` is the central-difference gradient of the Jacobi
pressure potential, and ``omega`` is the physical vorticity converted to lattice
units with ``dt_s``. Each component is clamped to ``[-max_force, max_force]``;
clamps are counted and reported to the caller (the engine logs them), never
silent.
"""
from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from core.field import LBMField

__all__ = ["ForceAssembler"]


class ForceAssembler:
    """Deterministic force-field builder for one LBM grid."""

    def __init__(self, alpha: float, beta: float, gamma: float, force_scale: float, max_force: float):
        for label, value in (("alpha", alpha), ("beta", beta), ("gamma", gamma),
                             ("force_scale", force_scale), ("max_force", max_force)):
            if not isinstance(value, (int, float)) or isinstance(value, bool) \
                    or not math.isfinite(float(value)) or value < 0.0:
                raise ValueError(f"{label} must be finite and >= 0")
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.gamma = float(gamma)
        self.force_scale = float(force_scale)
        self.max_force = float(max_force)
        self.last_clamped = 0

    def assemble(self, field: LBMField, actuator: Sequence[float]) -> Tuple[List[float], List[float], List[float]]:
        """Return ``(fx, fy, fz)`` force arrays in lattice units for ``field``."""
        if not isinstance(field, LBMField):
            raise TypeError("field must be an LBMField")
        if len(actuator) != 3:
            raise ValueError("actuator must have three components")
        act = []
        for a in actuator:
            if not math.isfinite(float(a)):
                raise ValueError("actuator must be finite")
            act.append(self.alpha * self.force_scale * float(a))
        n = field.n
        nx, ny, nz = field.nx, field.ny, field.nz
        ux, uy, uz = field.ux, field.uy, field.uz
        p = field.pressure
        wx, wy, wz = field.vorticity_x, field.vorticity_y, field.vorticity_z
        dt = field.dt_s
        xp, xm, yp, ym, zp, zm = field._xp, field._xm, field._yp, field._ym, field._zp, field._zm
        inv_2dx = 0.5 / field.dx_m
        beta = self.beta
        gamma = self.gamma
        lim = self.max_force
        fx = [0.0] * n
        fy = [0.0] * n
        fz = [0.0] * n
        clamped = 0
        for idx in range(n):
            # Pressure gradient (lattice potential / metre).
            gpx = (p[xp[idx]] - p[xm[idx]]) * inv_2dx
            gpy = (p[yp[idx]] - p[ym[idx]]) * inv_2dx
            gpz = (p[zp[idx]] - p[zm[idx]]) * inv_2dx
            # omega x u with omega converted from s^-1 to lattice units.
            ox, oy, oz = wx[idx] * dt, wy[idx] * dt, wz[idx] * dt
            ux_i, uy_i, uz_i = ux[idx], uy[idx], uz[idx]
            cx = oy * uz_i - oz * uy_i
            cy = oz * ux_i - ox * uz_i
            cz = ox * uy_i - oy * ux_i
            vx = act[0] - beta * gpx + gamma * cx
            vy = act[1] - beta * gpy + gamma * cy
            vz = act[2] - beta * gpz + gamma * cz
            if vx > lim:
                vx = lim
                clamped += 1
            elif vx < -lim:
                vx = -lim
                clamped += 1
            if vy > lim:
                vy = lim
                clamped += 1
            elif vy < -lim:
                vy = -lim
                clamped += 1
            if vz > lim:
                vz = lim
                clamped += 1
            elif vz < -lim:
                vz = -lim
                clamped += 1
            fx[idx], fy[idx], fz[idx] = vx, vy, vz
        self.last_clamped = clamped
        return fx, fy, fz
