# Generated parameter reference

Generated from `params/fluidfly-1.0.json` by `scripts/gen_params_doc.py`. Do not edit by hand.

| Key | Default | Contract / note |
|---|---|---|
| `grid.dx_m` | `1.0` | Lattice spacing in metres. |
| `grid.nx` | `6` | Grid cells along x. |
| `grid.ny` | `6` | Grid cells along y. |
| `grid.nz` | `6` | Grid cells along z. |
| `invariants.enabled` | `true` | Enable per-tick hard invariant checks. |
| `invariants.mass_drift_tolerance` | `1e-09` | Relative mass drift tolerance. |
| `meta.created_for` | `"fluidfly-1.0"` |  |
| `meta.description` | `"Default FLUIDFLY 1.0 parameter set. All physical quantities are in SI units unless the key says otherwise."` |  |
| `meta.name` | `"fluidfly-default"` |  |
| `physics.diffusion_m2_s` | `0.01` | Physical diffusion coefficient; diffusion number must be <= 1/6. |
| `physics.pressure_sweeps` | `3` | Jacobi pressure sweeps per tick. |
| `physics.q_threshold_s2` | `0.004` | Q-criterion threshold for publishing rendezvous candidates. |
| `physics.tau` | `0.62` | BGK relaxation time; must be > 0.5 and inside [tau_min, tau_max]. |
| `physics.tau_max` | `2.0` | Upper bound of the viscosity degradation ramp. |
| `physics.tau_min` | `0.51` | Lower bound of the viscosity degradation ramp. |
| `physics.u_max_m_s` | `1.0` | Expected maximum speed used for the CFL check. |
| `record.event_log_format` | `"fluidfly-eventlog-v1"` | Canonical event-log format identifier. |
| `record.hash_every` | `100` | State-hash cadence for snapshots/telemetry. |
| `schema_version` | `2` | Current parameter schema version; future versions are rejected at load. |
| `seed` | `42` | Master seed; partitioned into independent named RNG streams. |
| `time.dt_s` | `0.05` | Simulation timestep in seconds. |
| `time.max_ticks` | `1000` | Default tick limit for a run. |
| `time.sample_every` | `10` | Emit a sample event every N ticks. |

Schema version: `2`. Unknown keys, missing keys, wrong types, booleans-as-ints,
non-finite numbers, `tau <= 0.5`, `tau` outside `[tau_min, tau_max]`,
CFL > 1, and diffusion number > 1/6 are rejected at load with a typed `ConfigError`.
