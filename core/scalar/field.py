# SPDX-License-Identifier: Apache-2.0
"""Advection-diffusion of unaddressed command scalars on the periodic grid.

Equation (lattice units, ``dt_lu = dx_lu = 1``)::

    dc/dt + div(u * c) = D_lat * laplacian(c) - decay * c

Advection uses a conservative first-order upwind face flux so total mass is
conserved to roundoff for periodic boundaries and zero decay. Diffusion is the
7-point central Laplacian with ``D_lat = D_phys * dt_s / dx_m^2``. The caller
must keep the velocity CFL and diffusion number within the field invariants
(``max|u_lat| <= 1``, ``D_lat <= 1/6``).
"""
from __future__ import annotations

import math
import struct
from typing import List, Sequence

from core.field import LBMField

__all__ = ["ScalarField"]


class ScalarField:
    """Dense scalar concentration field with deposits and periodic transport."""

    def __init__(self, nx: int, ny: int, nz: int):
        for name, v in (("nx", nx), ("ny", ny), ("nz", nz)):
            if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                raise ValueError(f"{name} must be an integer >= 1")
        self.nx, self.ny, self.nz = nx, ny, nz
        self.n = nx * ny * nz
        self.values: List[float] = [0.0] * self.n

    def _index(self, cell: int) -> int:
        if not isinstance(cell, int) or isinstance(cell, bool) or not (0 <= cell < self.n):
            raise IndexError(f"cell {cell!r} outside [0, {self.n})")
        return cell

    def deposit(self, cell: int, amount: float) -> float:
        """Add a finite non-negative scalar mass to ``cell``; returns new value."""
        idx = self._index(cell)
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) or not math.isfinite(float(amount)) or amount < 0.0:
            raise ValueError("deposit amount must be finite and >= 0")
        self.values[idx] += float(amount)
        return self.values[idx]

    def mass(self) -> float:
        """Total scalar mass (exactly rounded, order-independent)."""
        return math.fsum(self.values)

    def step(self, field: LBMField, diffusion_m2_s: float, decay_per_tick: float = 0.0) -> None:
        """Advance one lattice tick using the velocity field and diffusivity."""
        if not isinstance(field, LBMField):
            raise TypeError("field must be an LBMField")
        if field.n != self.n:
            raise ValueError("scalar field and velocity field sizes differ")
        if not isinstance(diffusion_m2_s, (int, float)) or not math.isfinite(float(diffusion_m2_s)) or diffusion_m2_s < 0.0:
            raise ValueError("diffusion_m2_s must be finite and >= 0")
        if not isinstance(decay_per_tick, (int, float)) or not math.isfinite(float(decay_per_tick)) \
                or not (0.0 <= decay_per_tick <= 1.0):
            raise ValueError("decay_per_tick must be in [0, 1]")
        n = self.n
        c = self.values
        ux, uy, uz = field.ux, field.uy, field.uz
        xp, xm, yp, ym, zp, zm = field._xp, field._xm, field._yp, field._ym, field._zp, field._zm
        # Face fluxes in +x, +y, +z (periodic): flux = u_face * upwind(c).
        fx = [0.0] * n
        fy = [0.0] * n
        fz = [0.0] * n
        for idx in range(n):
            i = xp[idx]
            uf = 0.5 * (ux[idx] + ux[i])
            fx[idx] = uf * (c[idx] if uf >= 0.0 else c[i])
            i = yp[idx]
            uf = 0.5 * (uy[idx] + uy[i])
            fy[idx] = uf * (c[idx] if uf >= 0.0 else c[i])
            i = zp[idx]
            uf = 0.5 * (uz[idx] + uz[i])
            fz[idx] = uf * (c[idx] if uf >= 0.0 else c[i])
        d_lat = float(diffusion_m2_s) * field.dt_s / (field.dx_m * field.dx_m)
        keep = 1.0 - float(decay_per_tick)
        out = [0.0] * n
        for idx in range(n):
            outflow = (fx[idx] - fx[xm[idx]]) + (fy[idx] - fy[ym[idx]]) + (fz[idx] - fz[zm[idx]])
            lap = (c[xp[idx]] + c[xm[idx]] + c[yp[idx]] + c[ym[idx]]
                   + c[zp[idx]] + c[zm[idx]] - 6.0 * c[idx])
            val = (c[idx] - outflow + d_lat * lap) * keep
            if not math.isfinite(val):
                raise FloatingPointError(f"non-finite scalar concentration at cell {idx}")
            out[idx] = val
        self.values = out

    def state_bytes(self) -> bytes:
        """Canonical little-endian float64 bytes."""
        return struct.pack(f"<{self.n}d", *self.values)

    def restore_state_bytes(self, data: bytes) -> None:
        """Restore concentrations from canonical little-endian bytes."""
        if len(data) != self.n * 8:
            raise ValueError(f"scalar state bytes length {len(data)} != {self.n * 8}")
        values = list(struct.unpack(f"<{self.n}d", data))
        if not all(math.isfinite(v) for v in values):
            raise ValueError("scalar state contains non-finite values")
        self.values = values

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return f"ScalarField({self.nx}x{self.ny}x{self.nz}, mass={self.mass():.6g})"
