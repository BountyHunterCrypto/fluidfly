# SPDX-License-Identifier: Apache-2.0
"""Deterministic tick engine (Gate 2: LBM field layer wired in).

The engine owns the D3Q19 BGK field, a partitioned RNG registry, an event bus
(backed by the canonical event log), and the hard-invariant checks. It advances
only by integer ticks: there is no ambient clock and no display or I/O concern in
this module.

Per-tick phase order (deterministic):

1. LBM collision + periodic streaming (BGK, no forcing in Gate 2).
2. Hard invariants (when enabled): diffusion number, CFL, mass drift.
3. Q-criterion cores above threshold -> ``rendezvous`` events on the bus.
4. ``field_tick`` diagnostics event (pressure residual, speeds, mass drift).
5. Deterministic RNG draw; ``sample`` event every ``sample_every`` ticks.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, List, Optional

from core.agents import TracerSystem
from core.brain import BrainClock, BrainController, make_substrate
from core.config import Config
from core.coupling import ForceAssembler, make_bridge
from core.field import (
    LBMField,
    TauViolation,
    check_cfl,
    check_diffusion_number,
    check_mass_drift,
    check_tau,
)
from core.math import RngStreams
from core.record import EventLog
from core.scalar import ScalarField
from .bus import EventBus

__all__ = ["Engine"]


class Engine:
    """Headless deterministic simulation engine."""

    def __init__(self, config: Config):
        if not isinstance(config, Config):
            raise TypeError("Engine requires a validated core.config.Config")
        self.config = config
        self.tick = 0
        self.tau = check_tau(config.physics.tau)
        self.field = LBMField(config.grid.nx, config.grid.ny, config.grid.nz,
                              config.grid.dx_m, config.time.dt_s, self.tau)
        self.mass_reference = self.field.mass
        self.streams = RngStreams(config.seed)
        self._sim_rng = self.streams.get("sim")
        self.events = EventLog()
        self.bus = EventBus(self.events)
        self.last_cores: List[Dict[str, object]] = []
        self.diagnostics: Dict[str, Any] = self._make_diagnostics(0.0, 0.0, 0.0)
        self.bus.publish(0, "run_start", {
            "seed": config.seed,
            "schema_version": config.schema_version,
            "grid": [config.grid.nx, config.grid.ny, config.grid.nz],
            "dx_m": config.grid.dx_m,
            "dt_s": config.time.dt_s,
            "tau": config.physics.tau,
            "tau_min": config.physics.tau_min,
            "tau_max": config.physics.tau_max,
            "pressure_sweeps": config.physics.pressure_sweeps,
            "q_threshold_s2": config.physics.q_threshold_s2,
            "invariants_enabled": config.invariants.enabled,
        })

        # ---- Gate 3 optional closed-loop subsystems (disabled by default) ----
        self.tracers: Optional[TracerSystem] = None
        self.brain: Optional[BrainController] = None
        self.brain_clock: Optional[BrainClock] = None
        self.bridge = None
        self.force_assembler: Optional[ForceAssembler] = None
        self.scalar: Optional[ScalarField] = None
        self._pending_force = None
        self._scalar_last_sink = 0.0
        self._closed_loop_initialized = False

        if config.agents.enabled:
            bounds = (config.grid.nx * config.grid.dx_m,
                      config.grid.ny * config.grid.dx_m,
                      config.grid.nz * config.grid.dx_m)
            self.tracers = TracerSystem(config.agents.count, bounds, self.streams.get("agents"))
            self._closed_loop_initialized = True
        if config.brain.enabled:
            brain_rng = self.streams.get("brain")
            substrate = make_substrate(
                config.brain.backend, config.brain.n_neurons, brain_rng,
                clock_hz=config.brain.clock_hz, decimation_ms=config.brain.decimation_ms,
                normalize_fan_in=(config.brain.fan_in_normalization == "per_neuron"),
            )
            self.brain = BrainController(
                substrate, brain_rng, sensory_dim=6,
                kc_cells=config.brain.kc_cells, kc_k=config.brain.kc_k,
                clock_hz=config.brain.clock_hz, drive_gain=config.brain.drive_gain,
                sensory_gain=config.coupling.sensory_gain,
                readout_gain=config.coupling.readout_gain,
                plasticity_enabled=config.brain.plasticity_enabled,
                reward_gamma=config.coupling.reward_gamma,
                reward_lambda=config.coupling.reward_lambda,
                reward_eta=config.coupling.reward_eta,
            )
            self.brain_clock = BrainClock(config.brain.clock_hz, config.time.dt_s)
            self._closed_loop_initialized = True
        if config.coupling.enabled:
            self.bridge = make_bridge(config.coupling.bridge, config.coupling.sensory_gain,
                                      config.coupling.readout_gain)
            self.force_assembler = ForceAssembler(
                config.coupling.alpha, config.coupling.beta, config.coupling.gamma,
                config.coupling.force_scale, config.coupling.max_force,
            )
            self._closed_loop_initialized = True
        if config.scalar.enabled:
            self.scalar = ScalarField(config.grid.nx, config.grid.ny, config.grid.nz)
            if not (0 <= config.scalar.source_cell < self.scalar.n) or not (0 <= config.scalar.sink_cell < self.scalar.n):
                raise ValueError("scalar source_cell/sink_cell outside grid")
            self._closed_loop_initialized = True
        if self._closed_loop_initialized:
            self.bus.publish(0, "closed_loop_init", {
                "agents": config.agents.enabled, "brain": config.brain.enabled,
                "brain_backend": config.brain.backend, "coupling": config.coupling.enabled,
                "bridge": config.coupling.bridge, "scalar": config.scalar.enabled,
            })

    # ---- setup / control --------------------------------------------------
    def initialize_field_equilibrium(self, rho0: float = 1.0, ux=0.0, uy=0.0, uz=0.0) -> None:
        """Reset the field to a local-equilibrium state (lattice-unit velocities).

        Resets the mass reference used by the mass-drift invariant and publishes
        a ``field_initialized`` event.
        """
        self.field.initialize_equilibrium(rho0, ux, uy, uz)
        self.mass_reference = self.field.mass
        self.bus.publish(self.tick, "field_initialized", {
            "rho0": rho0,
            "max_speed_lattice": self.field.max_speed_lattice,
            "mass": self.field.mass,
        })

    def set_tau(self, tau: float) -> float:
        """Set the BGK relaxation time inside the configured viscosity ramp.

        Raises :class:`TauViolation` for ``tau <= 0.5`` or values outside
        ``[tau_min, tau_max]``. Never silently clamps (use :meth:`ramp_tau`).
        """
        t = check_tau(tau)
        lo, hi = self.config.physics.tau_min, self.config.physics.tau_max
        if not (lo <= t <= hi):
            raise TauViolation(f"tau {t} outside configured viscosity ramp [{lo}, {hi}]",
                               tick=self.tick, value=t)
        self.field.set_tau(t)
        self.tau = t
        self.bus.publish(self.tick, "viscosity_set", {
            "tau": t,
            "nu_lattice": self.field.viscosity_lattice(),
            "nu_m2_s": self.field.viscosity_m2_s(),
        })
        return t

    def ramp_tau(self, delta: float) -> float:
        """Viscosity degradation ramp: move tau by ``delta``, clamping to bounds.

        A clamp is logged as a ``viscosity_clamped`` event (never silent).
        """
        if not isinstance(delta, (int, float)) or isinstance(delta, bool) or not math.isfinite(float(delta)):
            raise ValueError("delta must be a finite number")
        lo, hi = self.config.physics.tau_min, self.config.physics.tau_max
        desired = self.tau + float(delta)
        applied = lo if desired < lo else hi if desired > hi else desired
        if applied != desired:
            self.bus.publish(self.tick, "viscosity_clamped", {
                "requested_tau": desired,
                "applied_tau": applied,
                "tau_min": lo,
                "tau_max": hi,
            })
        return self.set_tau(applied)

    # ---- invariants -------------------------------------------------------
    def _check_invariants(self) -> None:
        cfg = self.config
        check_diffusion_number(cfg.physics.diffusion_m2_s, cfg.time.dt_s, cfg.grid.dx_m, tick=self.tick)
        check_cfl(self.field.max_speed_lattice, tick=self.tick)
        check_mass_drift(self.field.mass, self.mass_reference,
                         cfg.invariants.mass_drift_tolerance, tick=self.tick)

    def _make_diagnostics(self, mass_drift: float, cfl: float, cores: int) -> Dict[str, Any]:
        dx, dt = self.config.grid.dx_m, self.config.time.dt_s
        return {
            "tick": self.tick,
            "pressure_residual": self.field.pressure_residual,
            "pressure_max": self.field.pressure_max,
            "max_speed_m_s": self.field.max_speed_lattice * dx / dt,
            "cfl": cfl,
            "mass_drift": mass_drift,
            "q_max_s2": self.field.q_max_s2,
            "vorticity_max_s": self.field.vorticity_max_s,
            "kinetic_energy_lattice": self.field.kinetic_energy,
            "cores": cores,
        }

    # ---- main step --------------------------------------------------------
    def _sensors(self) -> List[float]:
        """Six sensory features from the field and tracer population.

        [mean u_x, mean u_y, mean u_z (scaled), normalized centroid x/y in
        [-1, 1], normalized tracer spread in [0, ~1]]. All features are finite
        and documented in core/sim/README.md; the bridge maps them to drive.
        """
        field = self.field
        n = field.n
        ux_bar = sum(field.ux) / n
        uy_bar = sum(field.uy) / n
        uz_bar = sum(field.uz) / n
        cx_n = cy_n = spread_n = 0.0
        if self.tracers is not None and self.tracers.count:
            lx, ly, lz = self.tracers.bounds_m
            cx, cy, _cz = self.tracers.centroid_m()
            cx_n = 2.0 * cx / lx - 1.0
            cy_n = 2.0 * cy / ly - 1.0
            spread_n = self.tracers.spread_m() / ((lx + ly + lz) / 3.0)
        return [ux_bar * 10.0, uy_bar * 10.0, uz_bar * 10.0, cx_n, cy_n, spread_n]

    def _step_closed_loop(self) -> None:
        cfg = self.config
        if self.tracers is not None:
            self.tracers.step(self.field, cfg.time.dt_s, cfg.physics.diffusion_m2_s,
                              self.streams.get("agents"))
        if self.scalar is not None:
            sc = cfg.scalar
            if self.tick % sc.deposit_every == 0:
                self.scalar.deposit(sc.source_cell, sc.deposit_amount)
            self.scalar.step(self.field, cfg.physics.diffusion_m2_s, sc.decay_per_tick)
            sink = self.scalar.values[sc.sink_cell]
            if sink - self._scalar_last_sink >= sc.delivery_threshold:
                self._scalar_last_sink = sink
                reward = 1.0
                delta = None
                if self.brain is not None:
                    delta = self.brain.reinforce(reward, self._sensors())
                self.bus.publish(self.tick, "delivery", {
                    "sink_cell": sc.sink_cell, "sink_concentration": sink,
                    "reward": reward, "td_delta": delta,
                })
        if self.brain is not None and self.brain_clock is not None:
            features = self._sensors()
            if self.bridge is not None:
                features = self.bridge.sensors_to_features(features)
            due = self.brain_clock.advance(cfg.time.dt_s)
            for _ in range(due):
                self.brain.step(features)
            if due and self.force_assembler is not None and self.bridge is not None:
                actuator = self.brain.last_output["actuator"]
                force_cmd = self.bridge.readout_to_force(actuator)
                fx, fy, fz = self.force_assembler.assemble(self.field, force_cmd)
                self._pending_force = (fx, fy, fz)
                if self.force_assembler.last_clamped:
                    self.bus.publish(self.tick, "force_clamped", {
                        "clamped_components": self.force_assembler.last_clamped,
                        "max_force": cfg.coupling.max_force,
                    })
        if self.tick % cfg.time.sample_every == 0 and self._closed_loop_initialized:
            data: Dict[str, Any] = {"agents": self.tracers.count if self.tracers is not None else 0}
            if self.tracers is not None:
                data["centroid_m"] = list(self.tracers.centroid_m())
                data["spread_m"] = self.tracers.spread_m()
            if self.brain is not None:
                out = self.brain.last_output
                data.update({
                    "actuator": list(out["actuator"]),
                    "novelty": out["novelty"],
                    "heading": list(out["heading"]),
                    "spikes": out["spikes"],
                    "value": out["value"],
                    "brain_steps": self.brain.steps,
                })
            self.bus.publish(self.tick, "closed_loop", data)

    def step(self) -> int:
        """Advance exactly one tick and return the new tick number."""
        self.tick += 1
        force = self._pending_force
        self.field.step(force=force, pressure_sweeps=self.config.physics.pressure_sweeps)
        self._pending_force = None

        if self.config.invariants.enabled:
            self._check_invariants()

        cores = self.field.cores_above(self.config.physics.q_threshold_s2)
        self.last_cores = cores
        mass_drift = abs(self.field.mass - self.mass_reference)
        cfl = self.field.max_speed_lattice
        diag = self._make_diagnostics(mass_drift, cfl, len(cores))
        self.diagnostics = diag

        # Deterministic per-tick draw: proves stream state advances with ticks.
        u = self._sim_rng.next_f64()

        # Event order is part of the contract: diagnostics, rendezvous, sample.
        self.bus.publish(self.tick, "field_tick", {
            "pressure_residual": diag["pressure_residual"],
            "max_speed_m_s": diag["max_speed_m_s"],
            "cfl": diag["cfl"],
            "mass_drift": diag["mass_drift"],
            "q_max_s2": diag["q_max_s2"],
            "cores": len(cores),
        })
        for core in cores:
            self.bus.publish(self.tick, "rendezvous", core)
        if self._closed_loop_initialized:
            self._step_closed_loop()
        if self.tick % self.config.time.sample_every == 0:
            self.bus.publish(self.tick, "sample", {
                "u": u,
                "mass": self.field.mass,
                "pressure_residual": diag["pressure_residual"],
                "max_speed_m_s": diag["max_speed_m_s"],
            })
        return self.tick

    def run(self, ticks: Optional[int] = None) -> EventLog:
        """Run ``ticks`` ticks (default ``config.time.max_ticks``) and return the log."""
        n = self.config.time.max_ticks if ticks is None else ticks
        if not isinstance(n, int) or isinstance(n, bool) or n < 0:
            raise ValueError("ticks must be a non-negative integer")
        for _ in range(n):
            self.step()
        return self.events

    # ---- state ------------------------------------------------------------
    def state_dict(self) -> Dict[str, Any]:
        """Return a JSON-safe snapshot of engine state (populations + pressure)."""
        state: Dict[str, Any] = {
            "tick": self.tick,
            "tau": self.tau,
            "field": {
                "nx": self.field.nx,
                "ny": self.field.ny,
                "nz": self.field.nz,
                "dx_m": self.field.dx_m,
                "dt_s": self.field.dt_s,
                "f_le_hex": self.field.state_bytes().hex(),
                "pressure_le_hex": self.field.pressure_bytes().hex(),
            },
            "streams": self.streams.snapshot(),
        }
        if self.tracers is not None:
            state["tracers"] = self.tracers.state_dict()
        if self.brain is not None:
            state["brain"] = self.brain.state_dict()
        if self.brain_clock is not None:
            state["brain_clock"] = self.brain_clock.state_dict()
        if self.scalar is not None:
            state["scalar_le_hex"] = self.scalar.state_bytes().hex()
        if self._pending_force is not None:
            state["pending_force"] = [list(axis) for axis in self._pending_force]
        return state

    def state_hash(self) -> str:
        """SHA-256 over canonical state JSON (tick, tau, field, RNG states)."""
        material = json.dumps(self.state_dict(), sort_keys=True, separators=(",", ":"),
                              ensure_ascii=True, allow_nan=False).encode("utf-8")
        return hashlib.sha256(material).hexdigest()

    def log_hash(self) -> str:
        """SHA-256 of the canonical event-log bytes."""
        return self.events.sha256_hex()
