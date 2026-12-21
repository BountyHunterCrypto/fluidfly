# SPDX-License-Identifier: Apache-2.0
"""Versioned FLUIDFLY parameter schema, validation, and migration.

All simulation magic numbers live in ``params/fluidfly-1.0.json`` (schema
version 1). Validation is strict: unknown keys, missing keys, wrong types,
non-finite numbers, ``tau <= 0.5``, CFL > 1, and diffusion number > 1/6 are
rejected with :class:`ConfigError`. Nothing is silently clamped.
"""
from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Tuple

__all__ = [
    "CURRENT_SCHEMA_VERSION",
    "EVENT_LOG_FORMAT",
    "ConfigError",
    "GridConfig",
    "TimeConfig",
    "PhysicsConfig",
    "InvariantConfig",
    "RecordConfig",
    "Config",
    "migrate",
    "validate_config",
    "load_config",
    "config_to_dict",
    "PARAMETER_REFERENCE",
]

CURRENT_SCHEMA_VERSION = 2
EVENT_LOG_FORMAT = "fluidfly-eventlog-v1"


class ConfigError(ValueError):
    """Typed configuration failure carrying every validation issue found."""

    def __init__(self, errors):
        if isinstance(errors, str):
            errors = [errors]
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


@dataclass(frozen=True)
class GridConfig:
    """Grid dimensions and spacing in SI units."""

    nx: int
    ny: int
    nz: int
    dx_m: float


@dataclass(frozen=True)
class TimeConfig:
    """Fixed-step timing parameters (no wall clock is stored here)."""

    dt_s: float
    max_ticks: int
    sample_every: int


@dataclass(frozen=True)
class PhysicsConfig:
    """Field parameters. ``tau`` is the BGK relaxation time (> 0.5).

    ``tau_min``/``tau_max`` bound the viscosity degradation ramp. ``tau`` must
    lie inside that interval.
    """

    tau: float
    tau_min: float
    tau_max: float
    u_max_m_s: float
    diffusion_m2_s: float
    pressure_sweeps: int
    q_threshold_s2: float


@dataclass(frozen=True)
class InvariantConfig:
    """Hard-invariant checks run after every field tick when enabled."""

    enabled: bool
    mass_drift_tolerance: float


@dataclass(frozen=True)
class RecordConfig:
    """Event-log format and periodic hash cadence."""

    event_log_format: str
    hash_every: int


@dataclass(frozen=True)
class Config:
    """Validated, immutable simulation configuration."""

    schema_version: int
    seed: int
    grid: GridConfig
    time: TimeConfig
    physics: PhysicsConfig
    invariants: InvariantConfig
    record: RecordConfig
    meta: Dict[str, str]


# Human-readable parameter reference data used by docs generators and tests.
PARAMETER_REFERENCE: Tuple[Dict[str, str], ...] = (
    {"path": "schema_version", "type": "int", "default": "1", "constraints": "== 1", "description": "Parameter schema version."},
    {"path": "seed", "type": "int", "default": "42", "constraints": "0 <= seed <= 2**64-1", "description": "Master seed for partitioned PCG64 streams."},
    {"path": "grid.nx", "type": "int", "default": "16", "constraints": "1 <= nx <= 1024", "description": "Grid cells along x."},
    {"path": "grid.ny", "type": "int", "default": "16", "constraints": "1 <= ny <= 1024", "description": "Grid cells along y."},
    {"path": "grid.nz", "type": "int", "default": "16", "constraints": "1 <= nz <= 1024", "description": "Grid cells along z."},
    {"path": "grid.dx_m", "type": "float", "default": "1.0", "constraints": "> 0", "description": "Lattice spacing in metres."},
    {"path": "time.dt_s", "type": "float", "default": "0.05", "constraints": "> 0", "description": "Simulation tick in seconds."},
    {"path": "time.max_ticks", "type": "int", "default": "1000", "constraints": ">= 0", "description": "Default tick count for a run."},
    {"path": "time.sample_every", "type": "int", "default": "10", "constraints": ">= 1", "description": "Ticks between deterministic samples."},
    {"path": "physics.tau", "type": "float", "default": "0.62", "constraints": "> 0.5 and tau_min <= tau <= tau_max", "description": "BGK relaxation time in lattice units."},
    {"path": "physics.tau_min", "type": "float", "default": "0.51", "constraints": "> 0.5", "description": "Lower bound of the viscosity degradation ramp."},
    {"path": "physics.tau_max", "type": "float", "default": "2.0", "constraints": ">= tau_min", "description": "Upper bound of the viscosity degradation ramp."},
    {"path": "physics.u_max_m_s", "type": "float", "default": "1.0", "constraints": ">= 0; CFL = u_max*dt/dx <= 1", "description": "Maximum expected speed for the CFL check."},
    {"path": "physics.diffusion_m2_s", "type": "float", "default": "0.01", "constraints": ">= 0; D*dt/dx^2 <= 1/6", "description": "Scalar/tracer diffusivity in m^2/s."},
    {"path": "physics.pressure_sweeps", "type": "int", "default": "3", "constraints": ">= 0", "description": "Jacobi pressure sweeps per tick."},
    {"path": "physics.q_threshold_s2", "type": "float", "default": "0.004", "constraints": ">= 0", "description": "Q-criterion threshold for rendezvous cores (s^-2)."},
    {"path": "invariants.enabled", "type": "bool", "default": "true", "constraints": "bool", "description": "Check CFL, diffusion number, and mass drift after every tick."},
    {"path": "invariants.mass_drift_tolerance", "type": "float", "default": "1e-9", "constraints": ">= 0", "description": "Relative tolerance on |mass - reference_mass|."},
    {"path": "record.event_log_format", "type": "str", "default": EVENT_LOG_FORMAT, "constraints": "== " + EVENT_LOG_FORMAT, "description": "Event log wire format identifier."},
    {"path": "record.hash_every", "type": "int", "default": "100", "constraints": ">= 0", "description": "Ticks between state-hash records (0 disables)."},
)

_ALLOWED_TOP = {"schema_version", "meta", "seed", "grid", "time", "physics", "invariants", "record"}
_ALLOWED_META = {"name", "description", "created_for"}
_LEGACY_V0_KEYS = {"version", "seed", "tau", "grid", "dt", "dx_m", "u_max_m_s",
                   "diffusion_m2_s", "pressure_sweeps", "q_threshold_s2",
                   "max_ticks", "sample_every", "hash_every"}


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _mapping(v: Any, path: str, errors: List[str]) -> Mapping[str, Any]:
    if not isinstance(v, dict):
        errors.append(f"{path}: expected object, got {type(v).__name__}")
        return {}
    return v


def _check_keys(obj: Mapping[str, Any], required, optional, path: str, errors: List[str]) -> None:
    allowed = set(required) | set(optional)
    for key in obj:
        if key not in allowed:
            errors.append(f"{path}.{key}: unknown key")
    for key in required:
        if key not in obj:
            errors.append(f"{path}.{key}: missing required key")


def _get_int(obj: Mapping[str, Any], key: str, path: str, lo: int, hi: int, errors: List[str]) -> int:
    full = f"{path}.{key}"
    if key not in obj:
        return 0
    v = obj[key]
    if not _is_int(v):
        errors.append(f"{full}: expected integer, got {type(v).__name__}")
        return 0
    if v < lo or v > hi:
        errors.append(f"{full}: value {v} outside [{lo}, {hi}]")
    return v


def _get_float(obj: Mapping[str, Any], key: str, path: str, errors: List[str], *, gt: float | None = None,
               ge: float | None = None) -> float:
    full = f"{path}.{key}"
    if key not in obj:
        return 0.0
    v = obj[key]
    if not _is_number(v):
        errors.append(f"{full}: expected number, got {type(v).__name__}")
        return 0.0
    fv = float(v)
    if not math.isfinite(fv):
        errors.append(f"{full}: must be finite")
        return 0.0
    if gt is not None and not (fv > gt):
        errors.append(f"{full}: must be > {gt}, got {fv}")
    if ge is not None and not (fv >= ge):
        errors.append(f"{full}: must be >= {ge}, got {fv}")
    return fv


def validate_config(raw: Mapping[str, Any]) -> Config:
    """Validate a migrated schema-version-1 mapping and return a Config.

    Raises :class:`ConfigError` listing every issue; never clamps.
    """
    if not isinstance(raw, dict):
        raise ConfigError(f"config: expected object, got {type(raw).__name__}")
    errors: List[str] = []
    _check_keys(raw, _ALLOWED_TOP, (), "config", errors)

    version = raw.get("schema_version")
    if not _is_int(version):
        errors.append("config.schema_version: expected integer")
    elif version != CURRENT_SCHEMA_VERSION:
        if _is_int(version) and version > CURRENT_SCHEMA_VERSION:
            errors.append(f"config.schema_version: unsupported future version {version} "
                          f"(this build supports {CURRENT_SCHEMA_VERSION})")
        else:
            errors.append(f"config.schema_version: expected {CURRENT_SCHEMA_VERSION}, got {version}")

    seed = _get_int(raw, "seed", "config", 0, (1 << 64) - 1, errors)

    meta_raw = raw.get("meta")
    meta: Dict[str, str] = {}
    if meta_raw is not None:
        mm = _mapping(meta_raw, "config.meta", errors)
        _check_keys(mm, (), _ALLOWED_META, "config.meta", errors)
        for key, value in mm.items():
            if key in _ALLOWED_META:
                if not isinstance(value, str):
                    errors.append(f"config.meta.{key}: expected string")
                else:
                    meta[key] = value

    grid_raw = _mapping(raw.get("grid", {}), "config.grid", errors)
    _check_keys(grid_raw, ("nx", "ny", "nz", "dx_m"), (), "config.grid", errors)
    nx = _get_int(grid_raw, "nx", "config.grid", 1, 1024, errors)
    ny = _get_int(grid_raw, "ny", "config.grid", 1, 1024, errors)
    nz = _get_int(grid_raw, "nz", "config.grid", 1, 1024, errors)
    dx_m = _get_float(grid_raw, "dx_m", "config.grid", errors, gt=0.0)

    time_raw = _mapping(raw.get("time", {}), "config.time", errors)
    _check_keys(time_raw, ("dt_s", "max_ticks", "sample_every"), (), "config.time", errors)
    dt_s = _get_float(time_raw, "dt_s", "config.time", errors, gt=0.0)
    max_ticks = _get_int(time_raw, "max_ticks", "config.time", 0, 10 ** 12, errors)
    sample_every = _get_int(time_raw, "sample_every", "config.time", 1, 10 ** 9, errors)

    phys_raw = _mapping(raw.get("physics", {}), "config.physics", errors)
    _check_keys(phys_raw, ("tau", "tau_min", "tau_max", "u_max_m_s", "diffusion_m2_s",
                           "pressure_sweeps", "q_threshold_s2"), (), "config.physics", errors)
    tau = _get_float(phys_raw, "tau", "config.physics", errors, gt=0.5)
    tau_min = _get_float(phys_raw, "tau_min", "config.physics", errors, gt=0.5)
    tau_max = _get_float(phys_raw, "tau_max", "config.physics", errors, gt=0.5)
    if tau_min > 0.5 and tau_max > 0.5:
        if tau_max < tau_min:
            errors.append(f"config.physics.tau_max: {tau_max} is below tau_min {tau_min}")
        elif tau > 0.5 and not (tau_min <= tau <= tau_max):
            errors.append(f"config.physics.tau: {tau} outside viscosity ramp [{tau_min}, {tau_max}]")
    u_max = _get_float(phys_raw, "u_max_m_s", "config.physics", errors, ge=0.0)
    diffusion = _get_float(phys_raw, "diffusion_m2_s", "config.physics", errors, ge=0.0)
    sweeps = _get_int(phys_raw, "pressure_sweeps", "config.physics", 0, 10 ** 6, errors)
    q_threshold = _get_float(phys_raw, "q_threshold_s2", "config.physics", errors, ge=0.0)

    inv_raw = _mapping(raw.get("invariants", {}), "config.invariants", errors)
    _check_keys(inv_raw, ("enabled", "mass_drift_tolerance"), (), "config.invariants", errors)
    inv_enabled = inv_raw.get("enabled")
    if not isinstance(inv_enabled, bool):
        errors.append("config.invariants.enabled: expected boolean")
        inv_enabled = True
    mass_tol = _get_float(inv_raw, "mass_drift_tolerance", "config.invariants", errors, ge=0.0)

    rec_raw = _mapping(raw.get("record", {}), "config.record", errors)
    _check_keys(rec_raw, ("event_log_format", "hash_every"), (), "config.record", errors)
    fmt = rec_raw.get("event_log_format")
    if not isinstance(fmt, str):
        errors.append("config.record.event_log_format: expected string")
        fmt = ""
    elif fmt != EVENT_LOG_FORMAT:
        errors.append(f"config.record.event_log_format: expected {EVENT_LOG_FORMAT!r}, got {fmt!r}")
    hash_every = _get_int(rec_raw, "hash_every", "config.record", 0, 10 ** 12, errors)

    # Hard stability constraints checked at load (and again every tick in debug).
    if dx_m > 0.0 and dt_s > 0.0:
        cfl = u_max * dt_s / dx_m
        if cfl > 1.0:
            errors.append(f"config.physics: CFL = u_max*dt/dx = {cfl:.6g} exceeds 1.0")
        diff_no = diffusion * dt_s / (dx_m * dx_m)
        if diff_no > 1.0 / 6.0:
            errors.append(f"config.physics: diffusion number D*dt/dx^2 = {diff_no:.6g} exceeds 1/6")

    if errors:
        raise ConfigError(errors)

    return Config(
        schema_version=CURRENT_SCHEMA_VERSION,
        seed=seed,
        grid=GridConfig(nx=nx, ny=ny, nz=nz, dx_m=dx_m),
        time=TimeConfig(dt_s=dt_s, max_ticks=max_ticks, sample_every=sample_every),
        physics=PhysicsConfig(tau=tau, tau_min=tau_min, tau_max=tau_max,
                              u_max_m_s=u_max, diffusion_m2_s=diffusion,
                              pressure_sweeps=sweeps, q_threshold_s2=q_threshold),
        invariants=InvariantConfig(enabled=inv_enabled, mass_drift_tolerance=mass_tol),
        record=RecordConfig(event_log_format=fmt, hash_every=hash_every),
        meta=meta,
    )


def migrate(raw: Mapping[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """Migrate a raw parameter mapping forward to the current schema version.

    Returns ``(migrated_mapping, steps)`` where ``steps`` records every change
    made. Unknown legacy keys or future versions raise :class:`ConfigError`.
    """
    if not isinstance(raw, dict):
        raise ConfigError(f"config: expected object, got {type(raw).__name__}")
    data = copy.deepcopy(raw)
    steps: List[str] = []
    version = data.get("schema_version", 0)
    if not _is_int(version):
        raise ConfigError(f"config.schema_version: expected integer, got {type(version).__name__}")
    if version > CURRENT_SCHEMA_VERSION:
        raise ConfigError(f"config.schema_version: unsupported future version {version}")
    if version < 0:
        raise ConfigError(f"config.schema_version: negative version {version}")

    if version == 0:
        unknown = sorted(k for k in data if k not in _LEGACY_V0_KEYS)
        if unknown:
            raise ConfigError([f"config.{k}: unknown legacy key" for k in unknown])
        grid = data.get("grid", [16, 16, 16])
        if not isinstance(grid, (list, tuple)) or len(grid) != 3:
            raise ConfigError("config.grid: legacy v0 grid must be [nx, ny, nz]")
        data = {
            "schema_version": 1,
            "meta": {
                "name": "migrated-v0",
                "description": "Migrated from legacy schema version 0.",
                "created_for": "fluidfly-1.0",
            },
            "seed": data.get("seed", 42),
            "grid": {"nx": grid[0], "ny": grid[1], "nz": grid[2], "dx_m": data.get("dx_m", 1.0)},
            "time": {
                "dt_s": data.get("dt", 0.05),
                "max_ticks": data.get("max_ticks", 1000),
                "sample_every": data.get("sample_every", 10),
            },
            "physics": {
                "tau": data.get("tau", 0.62),
                "u_max_m_s": data.get("u_max_m_s", 1.0),
                "diffusion_m2_s": data.get("diffusion_m2_s", 0.01),
                "pressure_sweeps": data.get("pressure_sweeps", 3),
                "q_threshold_s2": data.get("q_threshold_s2", 0.004),
            },
            "record": {
                "event_log_format": EVENT_LOG_FORMAT,
                "hash_every": data.get("hash_every", 100),
            },
        }
        steps.append("v0->v1: wrapped flat legacy keys into grid/time/physics/record sections")
        version = 1

    if version == 1:
        phys = data.get("physics")
        if isinstance(phys, dict):
            phys.setdefault("tau_min", 0.51)
            phys.setdefault("tau_max", 2.0)
        data["invariants"] = {
            "enabled": True,
            "mass_drift_tolerance": 1e-9,
        }
        data["schema_version"] = 2
        steps.append("v1->v2: added physics.tau_min/tau_max and invariants checks")
    return data, steps


def config_to_dict(config: Config) -> Dict[str, Any]:
    """Return a JSON-safe mapping for a validated Config."""
    return {
        "schema_version": config.schema_version,
        "meta": dict(config.meta),
        "seed": config.seed,
        "grid": {"nx": config.grid.nx, "ny": config.grid.ny, "nz": config.grid.nz, "dx_m": config.grid.dx_m},
        "time": {"dt_s": config.time.dt_s, "max_ticks": config.time.max_ticks,
                 "sample_every": config.time.sample_every},
        "physics": {"tau": config.physics.tau, "tau_min": config.physics.tau_min,
                    "tau_max": config.physics.tau_max, "u_max_m_s": config.physics.u_max_m_s,
                    "diffusion_m2_s": config.physics.diffusion_m2_s,
                    "pressure_sweeps": config.physics.pressure_sweeps,
                    "q_threshold_s2": config.physics.q_threshold_s2},
        "invariants": {"enabled": config.invariants.enabled,
                       "mass_drift_tolerance": config.invariants.mass_drift_tolerance},
        "record": {"event_log_format": config.record.event_log_format, "hash_every": config.record.hash_every},
    }


def load_config(path) -> Config:
    """Read, migrate, and strictly validate a parameter file."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"cannot read config {path}: {exc}") from exc
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(f"invalid JSON in {path}: {exc}") from exc
    data, _steps = migrate(raw)
    return validate_config(data)
