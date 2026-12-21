# SPDX-License-Identifier: Apache-2.0
"""Optional native tracer accelerator (Gate 6 Q4).

Loads native/fast_tracers.{dll,so,dylib} through ctypes (stdlib) and exposes
`NativeTracerSystem` with the same constructor/step contract as
`core.agents.TracerSystem`. This lives in plugins/, never in core; core stays
pure Python. Tests verify bit-identical positions and RNG state against the
reference TracerSystem. Build with `python scripts/build_fast_tracers.py`.
"""
from __future__ import annotations

import ctypes
import math
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

from core.agents import TracerSystem
from core.field import LBMField
from core.math import PCG64, MASK64

__all__ = ["library_path", "NativeTracerSystem", "native_available"]

ROOT = Path(__file__).resolve().parent.parent


def library_path() -> Path:
    """Return the platform-specific path of the compiled native tracer kernel."""
    if sys.platform.startswith("win"):
        return ROOT / "native" / "fast_tracers.dll"
    if sys.platform == "darwin":
        return ROOT / "native" / "libfast_tracers.dylib"
    return ROOT / "native" / "libfast_tracers.so"


def native_available() -> bool:
    """Return True when the native tracer kernel library has been built."""
    return library_path().exists()


class NativeTracerSystem:
    """ctypes wrapper around the C tracer kernel (optional accelerator)."""

    def __init__(self, count: int, bounds_m: Sequence[float], rng: PCG64,
                 lib_path: Path | None = None):
        path = Path(lib_path) if lib_path is not None else library_path()
        if not path.exists():
            raise FileNotFoundError(
                f"native tracer library not built: {path}; run python scripts/build_fast_tracers.py")
        self._lib = ctypes.CDLL(str(path))
        self._lib.tracer_step.argtypes = [
            ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_double), ctypes.c_int,
            ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_double),
            ctypes.POINTER(ctypes.c_double), ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_double, ctypes.c_double, ctypes.c_double,
            ctypes.c_double, ctypes.c_double, ctypes.c_double,
            ctypes.POINTER(ctypes.c_uint64),
        ]
        self._lib.tracer_step.restype = None
        self.count = count
        self.bounds_m: Tuple[float, float, float] = tuple(float(v) for v in bounds_m)  # type: ignore[assignment]
        # Reuse the reference constructor for identical initial positions/draw order.
        ref = TracerSystem(count, self.bounds_m, rng)
        self._xs = (ctypes.c_double * count)(*[t.x_m for t in ref.tracers])
        self._ys = (ctypes.c_double * count)(*[t.y_m for t in ref.tracers])
        self._zs = (ctypes.c_double * count)(*[t.z_m for t in ref.tracers])

    def step(self, field: LBMField, dt_s: float, diffusion_m2_s: float, rng: PCG64) -> None:
        if not isinstance(field, LBMField):
            raise TypeError("field must be an LBMField")
        if not isinstance(dt_s, (int, float)) or isinstance(dt_s, bool) \
                or not math.isfinite(float(dt_s)) or dt_s <= 0.0:
            raise ValueError("dt_s must be finite and > 0")
        if not isinstance(diffusion_m2_s, (int, float)) or isinstance(diffusion_m2_s, bool) \
                or not math.isfinite(float(diffusion_m2_s)) or diffusion_m2_s < 0.0:
            raise ValueError("diffusion_m2_s must be finite and >= 0")
        if not isinstance(rng, PCG64):
            raise TypeError("rng must be a core.math.PCG64")
        nfield = field.n
        ux = (ctypes.c_double * nfield)(*field.ux)
        uy = (ctypes.c_double * nfield)(*field.uy)
        uz = (ctypes.c_double * nfield)(*field.uz)
        state = (ctypes.c_uint64 * 4)(
            rng.state & MASK64, (rng.state >> 64) & MASK64,
            rng.inc & MASK64, (rng.inc >> 64) & MASK64,
        )
        lx, ly, lz = self.bounds_m
        self._lib.tracer_step(
            self._xs, self._ys, self._zs, self.count,
            ux, uy, uz, field.nx, field.ny, field.nz,
            field.dx_m, float(dt_s), float(diffusion_m2_s), lx, ly, lz, state,
        )
        rng.state = int(state[0]) | (int(state[1]) << 64)
        rng.inc = int(state[2]) | (int(state[3]) << 64)

    def state_dict(self) -> List[List[float]]:
        return [[self._xs[i], self._ys[i], self._zs[i]] for i in range(self.count)]

    def restore(self, positions: Sequence[Sequence[float]]) -> None:
        """Restore positions from :meth:`state_dict` output."""
        if len(positions) != self.count:
            raise ValueError("position count does not match tracer population")
        for i, pos in enumerate(positions):
            if len(pos) != 3:
                raise ValueError("each tracer position must have three coordinates")
            self._xs[i] = float(pos[0])
            self._ys[i] = float(pos[1])
            self._zs[i] = float(pos[2])

    def centroid_m(self) -> Tuple[float, float, float]:
        """Arithmetic mean position in metres (non-periodic mean, diagnostic)."""
        if self.count == 0:
            return (0.0, 0.0, 0.0)
        n = float(self.count)
        return (sum(self._xs[i] for i in range(self.count)) / n,
                sum(self._ys[i] for i in range(self.count)) / n,
                sum(self._zs[i] for i in range(self.count)) / n)

    def spread_m(self) -> float:
        """RMS distance from the centroid in metres."""
        if self.count == 0:
            return 0.0
        cx, cy, cz = self.centroid_m()
        total = 0.0
        for i in range(self.count):
            dx = self._xs[i] - cx
            dy = self._ys[i] - cy
            dz = self._zs[i] - cz
            total += dx * dx + dy * dy + dz * dz
        return math.sqrt(total / self.count)
