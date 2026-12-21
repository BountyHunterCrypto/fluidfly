# Generated parameter reference

Generated from `params/fluidfly-1.0.json` by `scripts/gen_params_doc.py`. Do not edit by hand.

| Key | Default | Contract / note |
|---|---|---|
| `agents.count` | `8` | Number of tracer agents when enabled. |
| `agents.enabled` | `false` | Enable Lagrangian tracer agents (Gate 3). |
| `agents.sense_radius_m` | `2.0` | Sensing radius in metres for local field sampling. |
| `brain.backend` | `"surrogate"` | Neural substrate backend: surrogate, shiu, full-cns, eon-bridge. |
| `brain.clock_hz` | `240.0` | Brain clock rate in hertz, decoupled from the sim tick (default 240). |
| `brain.decimation_ms` | `15.0` | Full-CNS update decimation in milliseconds (default 15). |
| `brain.drive_gain` | `2000.0` | Sensor-to-neuron drive gain in mV/s per weighted feature. |
| `brain.enabled` | `false` | Enable the neural substrate and subcircuits (Gate 3). |
| `brain.fan_in_normalization` | `"per_neuron"` | Per-neuron fan-in normalization at load: none or per_neuron. |
| `brain.full_cns_artifact` | `""` |  |
| `brain.kc_cells` | `64` | Kenyon cells in the sparse novelty code. |
| `brain.kc_k` | `6` | Active Kenyon cells per sparse code (k of n). |
| `brain.n_neurons` | `64` | Neuron count for the surrogate backend or fallback graph. |
| `brain.plasticity_enabled` | `false` | Optional non-biological plasticity module; off by default. |
| `brain.subsample` | `0` | Subsample size for full-cns (0 = all available). |
| `coupling.alpha` | `0.6` | Weight on descending actuator in body force. |
| `coupling.beta` | `0.35` | Weight on pressure gradient in body force. |
| `coupling.bridge` | `"linear"` | Bridge implementation: linear or saturating. |
| `coupling.enabled` | `false` | Enable closed-loop coupling (requires brain and agents enabled). |
| `coupling.force_scale` | `0.0001` | Scales actuator into lattice force units. |
| `coupling.gamma` | `0.25` | Weight on vorticity cross velocity in body force. |
| `coupling.max_force` | `0.00025` | Per-cell force clamp; clamps are logged as events. |
| `coupling.readout_gain` | `1.0` | Gain applied to descending readout. |
| `coupling.reward_eta` | `0.01` | TD learning rate. |
| `coupling.reward_gamma` | `0.92` | TD discount factor. |
| `coupling.reward_lambda` | `0.9` | TD eligibility trace decay. |
| `coupling.sensory_gain` | `1.0` | Gain applied to sensory features before neuron drive. |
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
| `scalar.decay_per_tick` | `0.0` | First-order scalar decay per tick. |
| `scalar.delivery_threshold` | `0.05` | Sink concentration increase that counts as delivery. |
| `scalar.deposit_amount` | `1.0` | Scalar mass deposited per deposit event. |
| `scalar.deposit_every` | `20` | Ticks between scalar deposits. |
| `scalar.enabled` | `false` | Enable the advected command scalar field. |
| `scalar.sink_cell` | `5` | Cell index where delivery is measured. |
| `scalar.source_cell` | `0` | Cell index where command scalar is deposited. |
| `schema_version` | `3` | Current parameter schema version; future versions are rejected at load. |
| `seed` | `42` | Master seed; partitioned into independent named RNG streams. |
| `time.dt_s` | `0.05` | Simulation timestep in seconds. |
| `time.max_ticks` | `1000` | Default tick limit for a run. |
| `time.sample_every` | `10` | Emit a sample event every N ticks. |

Schema version: `2`. Unknown keys, missing keys, wrong types, booleans-as-ints,
non-finite numbers, `tau <= 0.5`, `tau` outside `[tau_min, tau_max]`,
CFL > 1, and diffusion number > 1/6 are rejected at load with a typed `ConfigError`.
