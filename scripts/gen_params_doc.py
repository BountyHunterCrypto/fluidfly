#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate docs/PARAMETERS.md from params/fluidfly-1.0.json."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"
OUT = ROOT / "docs" / "PARAMETERS.md"

NOTES = {
    "schema_version": "Current parameter schema version; future versions are rejected at load.",
    "seed": "Master seed; partitioned into independent named RNG streams.",
    "grid.nx": "Grid cells along x.",
    "grid.ny": "Grid cells along y.",
    "grid.nz": "Grid cells along z.",
    "grid.dx_m": "Lattice spacing in metres.",
    "time.dt_s": "Simulation timestep in seconds.",
    "time.max_ticks": "Default tick limit for a run.",
    "time.sample_every": "Emit a sample event every N ticks.",
    "physics.tau": "BGK relaxation time; must be > 0.5 and inside [tau_min, tau_max].",
    "physics.tau_min": "Lower bound of the viscosity degradation ramp.",
    "physics.tau_max": "Upper bound of the viscosity degradation ramp.",
    "physics.u_max_m_s": "Expected maximum speed used for the CFL check.",
    "physics.diffusion_m2_s": "Physical diffusion coefficient; diffusion number must be <= 1/6.",
    "physics.pressure_sweeps": "Jacobi pressure sweeps per tick.",
    "physics.q_threshold_s2": "Q-criterion threshold for publishing rendezvous candidates.",
    "invariants.enabled": "Enable per-tick hard invariant checks.",
    "invariants.mass_drift_tolerance": "Relative mass drift tolerance.",
    "agents.enabled": "Enable Lagrangian tracer agents (Gate 3).",
    "agents.count": "Number of tracer agents when enabled.",
    "agents.sense_radius_m": "Sensing radius in metres for local field sampling.",
    "brain.enabled": "Enable the neural substrate and subcircuits (Gate 3).",
    "brain.backend": "Neural substrate backend: surrogate, shiu, full-cns, eon-bridge.",
    "brain.n_neurons": "Neuron count for the surrogate backend or fallback graph.",
    "brain.subsample": "Subsample size for full-cns (0 = all available).",
    "brain.kc_cells": "Kenyon cells in the sparse novelty code.",
    "brain.kc_k": "Active Kenyon cells per sparse code (k of n).",
    "brain.clock_hz": "Brain clock rate in hertz, decoupled from the sim tick (default 240).",
    "brain.decimation_ms": "Full-CNS update decimation in milliseconds (default 15).",
    "brain.fan_in_normalization": "Per-neuron fan-in normalization at load: none or per_neuron.",
    "brain.plasticity_enabled": "Optional non-biological plasticity module; off by default.",
    "brain.drive_gain": "Sensor-to-neuron drive gain in mV/s per weighted feature.",
    "coupling.enabled": "Enable closed-loop coupling (requires brain and agents enabled).",
    "coupling.bridge": "Bridge implementation: linear or saturating.",
    "coupling.alpha": "Weight on descending actuator in body force.",
    "coupling.beta": "Weight on pressure gradient in body force.",
    "coupling.gamma": "Weight on vorticity cross velocity in body force.",
    "coupling.sensory_gain": "Gain applied to sensory features before neuron drive.",
    "coupling.readout_gain": "Gain applied to descending readout.",
    "coupling.force_scale": "Scales actuator into lattice force units.",
    "coupling.max_force": "Per-cell force clamp; clamps are logged as events.",
    "coupling.reward_gamma": "TD discount factor.",
    "coupling.reward_lambda": "TD eligibility trace decay.",
    "coupling.reward_eta": "TD learning rate.",
    "scalar.enabled": "Enable the advected command scalar field.",
    "scalar.source_cell": "Cell index where command scalar is deposited.",
    "scalar.sink_cell": "Cell index where delivery is measured.",
    "scalar.deposit_every": "Ticks between scalar deposits.",
    "scalar.deposit_amount": "Scalar mass deposited per deposit event.",
    "scalar.delivery_threshold": "Sink concentration increase that counts as delivery.",
    "scalar.decay_per_tick": "First-order scalar decay per tick.",
    "record.event_log_format": "Canonical event-log format identifier.",
    "record.hash_every": "State-hash cadence for snapshots/telemetry.",
}


def flatten(value: Any, prefix: str = "") -> list[tuple[str, Any]]:
    rows: list[tuple[str, Any]] = []
    if isinstance(value, dict):
        for key in sorted(value):
            child = f"{prefix}.{key}" if prefix else key
            rows.extend(flatten(value[key], child))
    elif isinstance(value, list):
        rows.append((prefix, json.dumps(value)))
    else:
        rows.append((prefix, value))
    return rows


def generate() -> str:
    data = json.loads(PARAMS.read_text(encoding="utf-8"))
    rows = flatten(data)
    out = [
        "# Generated parameter reference",
        "",
        "Generated from `params/fluidfly-1.0.json` by `scripts/gen_params_doc.py`. Do not edit by hand.",
        "",
        "| Key | Default | Contract / note |",
        "|---|---|---|",
    ]
    for key, value in rows:
        rendered = json.dumps(value) if isinstance(value, str) else str(value).lower() if isinstance(value, bool) else str(value)
        note = NOTES.get(key, "")
        out.append(f"| `{key}` | `{rendered}` | {note} |")
    out.extend(
        [
            "",
            "Schema version: `2`. Unknown keys, missing keys, wrong types, booleans-as-ints,",
            "non-finite numbers, `tau <= 0.5`, `tau` outside `[tau_min, tau_max]`,",
            "CFL > 1, and diffusion number > 1/6 are rejected at load with a typed `ConfigError`.",
            "",
        ]
    )
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if docs/PARAMETERS.md is stale")
    args = parser.parse_args()
    content = generate()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != content:
            print("PARAMETERS.md is stale; run python scripts/gen_params_doc.py", file=sys.stderr)
            return 1
        print("PARAMETERS.md is up to date")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(content, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(content)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
