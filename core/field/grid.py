# SPDX-License-Identifier: Apache-2.0
"""Minimal deterministic scalar grid (Gate 1 foundation for the field layer).

Gate 2 extends this package with D3Q19 distributions, BGK collision, Jacobi
pressure, vorticity, and the Q-criterion. The Gate 1 grid stores one scalar per
cell, sums mass with ``math.fsum`` (order-independent and deterministic), and
serializes to canonical little-endian IEEE-754 doubles.
"""
from __future__ import annotations

import math
import struct
from typing import Iterable, List

__all__ = ["ScalarGrid"]


class ScalarGrid:
    """Dense row-major (x fastest) scalar grid with canonical serialization."""

    __slots__ = ("nx", "ny", "nz", "dx_m", "values")

    def __init__(self, nx: int, ny: int, nz: int, dx_m: float, values: Iterable[float] | None = None):
        for name, v in (("nx", nx), ("ny", ny), ("nz", nz)):
            if not isinstance(v, int) or isinstance(v, bool) or v < 1:
                raise ValueError(f"{name} must be an integer >= 1")
        if not isinstance(dx_m, (int, float)) or isinstance(dx_m, bool) or not math.isfinite(float(dx_m)) or dx_m <= 0:
            raise ValueError("dx_m must be a finite number > 0")
        self.nx, self.ny, self.nz = nx, ny, nz
        self.dx_m = float(dx_m)
        size = nx * ny * nz
        if values is None:
            self.values: List[float] = [0.0] * size
        else:
            vals = [float(v) for v in values]
            if len(vals) != size:
                raise ValueError(f"values length {len(vals)} does not match grid size {size}")
            if not all(math.isfinite(v) for v in vals):
                raise ValueError("grid values must all be finite")
            self.values = vals

    @classmethod
    def zeros(cls, nx: int, ny: int, nz: int, dx_m: float) -> "ScalarGrid":
        """Create an all-zero grid."""
        return cls(nx, ny, nz, dx_m)

    def total(self) -> float:
        """Return the exact-order-independent sum of all cell values."""
        return math.fsum(self.values)

    def copy(self) -> "ScalarGrid":
        """Return an independent deep copy."""
        return ScalarGrid(self.nx, self.ny, self.nz, self.dx_m, self.values)

    def to_bytes(self) -> bytes:
        """Canonical little-endian float64 bytes (cross-platform stable)."""
        return struct.pack(f"<{len(self.values)}d", *self.values)

    def __len__(self) -> int:
        return len(self.values)

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return f"ScalarGrid({self.nx}x{self.ny}x{self.nz}, dx_m={self.dx_m})"
