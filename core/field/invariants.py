# SPDX-License-Identifier: Apache-2.0
"""Typed hard-invariant errors and checks for the field layer.

Invariant violations always raise; they are never warnings and are never
caught-and-continued by the engine. Checks are cheap and run after every field
tick when ``config.invariants.enabled`` is true.
"""
from __future__ import annotations

import math

__all__ = [
    "InvariantError",
    "TauViolation",
    "CFLViolation",
    "DiffusionNumberViolation",
    "MassDriftViolation",
    "check_tau",
    "check_cfl",
    "diffusion_number",
    "check_diffusion_number",
    "check_mass_drift",
]

CFL_LIMIT = 1.0
DIFFUSION_LIMIT = 1.0 / 6.0
TAU_MIN_STRICT = 0.5


class InvariantError(RuntimeError):
    """Base class for every hard physics invariant violation."""

    def __init__(self, name: str, message: str, tick: int | None = None,
                 value: float | None = None, limit: float | None = None):
        self.name = name
        self.tick = tick
        self.value = value
        self.limit = limit
        prefix = f"[tick {tick}] " if tick is not None else ""
        super().__init__(f"{prefix}{name}: {message}")


class TauViolation(InvariantError):
    """BGK relaxation time ``tau`` is not strictly greater than 0.5."""

    def __init__(self, message: str, tick: int | None = None, value: float | None = None):
        super().__init__("tau", message, tick=tick, value=value, limit=TAU_MIN_STRICT)


class CFLViolation(InvariantError):
    """Lattice speed / CFL number exceeds 1."""

    def __init__(self, message: str, tick: int | None = None, value: float | None = None,
                 limit: float | None = CFL_LIMIT):
        super().__init__("cfl", message, tick=tick, value=value, limit=limit)


class DiffusionNumberViolation(InvariantError):
    """Diffusion number D*dt/dx^2 exceeds 1/6."""

    def __init__(self, message: str, tick: int | None = None, value: float | None = None,
                 limit: float | None = DIFFUSION_LIMIT):
        super().__init__("diffusion_number", message, tick=tick, value=value, limit=limit)


class MassDriftViolation(InvariantError):
    """Total density drifted beyond the configured tolerance."""

    def __init__(self, message: str, tick: int | None = None, value: float | None = None,
                 limit: float | None = None):
        super().__init__("mass_drift", message, tick=tick, value=value, limit=limit)


def check_tau(tau: float) -> float:
    """Raise :class:`TauViolation` unless ``tau`` is finite and > 0.5."""
    if not isinstance(tau, (int, float)) or isinstance(tau, bool) or not math.isfinite(float(tau)):
        raise TauViolation(f"tau must be a finite number, got {tau!r}", value=None)
    t = float(tau)
    if not (t > TAU_MIN_STRICT):
        raise TauViolation(f"tau must be > 0.5 for non-negative viscosity, got {t}", value=t)
    return t


def check_cfl(max_speed_lattice: float, tick: int | None = None) -> float:
    """Check ``max |u_lattice| <= 1`` (equal to u_phys*dt/dx) and return it."""
    if not isinstance(max_speed_lattice, (int, float)) or not math.isfinite(float(max_speed_lattice)):
        raise CFLViolation("CFL check received a non-finite speed", tick=tick, value=None, limit=CFL_LIMIT)
    value = float(max_speed_lattice)
    if value < 0.0:
        raise CFLViolation("CFL check received a negative speed", tick=tick, value=value, limit=CFL_LIMIT)
    if value > CFL_LIMIT:
        raise CFLViolation(f"CFL = {value:.6g} exceeds {CFL_LIMIT}", tick=tick, value=value, limit=CFL_LIMIT)
    return value


def diffusion_number(diffusion_m2_s: float, dt_s: float, dx_m: float) -> float:
    """Return D*dt/dx^2 for SI inputs."""
    if dx_m <= 0.0:
        raise ValueError("dx_m must be > 0")
    return diffusion_m2_s * dt_s / (dx_m * dx_m)


def check_diffusion_number(diffusion_m2_s: float, dt_s: float, dx_m: float,
                           tick: int | None = None) -> float:
    """Raise :class:`DiffusionNumberViolation` if D*dt/dx^2 > 1/6."""
    value = diffusion_number(diffusion_m2_s, dt_s, dx_m)
    if not math.isfinite(value):
        raise DiffusionNumberViolation("diffusion number is non-finite", tick=tick,
                                       value=value, limit=DIFFUSION_LIMIT)
    if value > DIFFUSION_LIMIT:
        raise DiffusionNumberViolation(
            f"diffusion number D*dt/dx^2 = {value:.6g} exceeds 1/6", tick=tick,
            value=value, limit=DIFFUSION_LIMIT)
    return value


def check_mass_drift(mass: float, reference_mass: float, tolerance: float,
                     tick: int | None = None) -> float:
    """Raise :class:`MassDriftViolation` if |mass-reference| > tolerance*max(1,|reference|)."""
    if not (math.isfinite(mass) and math.isfinite(reference_mass) and math.isfinite(tolerance)):
        raise MassDriftViolation("non-finite mass or tolerance", tick=tick)
    if tolerance < 0.0:
        raise MassDriftViolation("mass drift tolerance must be >= 0", tick=tick, value=tolerance)
    drift = abs(mass - reference_mass)
    allowed = tolerance * max(1.0, abs(reference_mass))
    if drift > allowed:
        raise MassDriftViolation(
            f"mass drift {drift:.6g} exceeds allowed {allowed:.6g} "
            f"(mass={mass:.12g}, reference={reference_mass:.12g})",
            tick=tick, value=drift, limit=allowed)
    return drift
