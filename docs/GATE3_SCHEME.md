# FLUIDFLY — Gate 3 scheme in detail

This document explains what Gate 3 adds, how every piece works, and how the
pieces connect. It describes the implementation currently in the repository
(`core/agents`, `core/brain`, `core/coupling`, `core/scalar`, `core/sim/engine.py`,
`tools/gate3_*.py`, and schema v3).

**Status:** Gates 1, 2, and 3 are implemented and tested (125 unit tests).
Gate 4 (input tape/replay, snapshots, metric sinks) is next.

**What this is:** a deterministic, headless simulation engine with a
connectome-constrained LIF controller. **What it is not:** a mind upload, a
validated biological emulation, a network tool, or a game. Say
*connectome-constrained*, never "uploaded fly" or "uploaded mind".

---

## 1. System picture

```
                     +------------------------------+
                     |  params/fluidfly-1.0.json    |
                     |  schema v3: grid, physics,   |
                     |  agents, brain, coupling,    |
                     |  scalar, record              |
                     +--------------+---------------+
                                    |
                                    v
  +---------------------------------+----------------------------------+
  |                         core.sim.Engine                            |
  |                                                                    |
  |  sensors: [mean ux,uy,uz, centroid x/y, spread]                    |
  |        |                                                           |
  |        v                                                           |
  |  Bridge.sensors_to_features  ->  BrainController                   |
  |                                   |-- SparseKC (k-of-n novelty)    |
  |                                   |-- substrate (4 backends)       |
  |                                   |-- DescendingReadout -> actuator |
  |                                   |-- CentralComplex heading       |
  |                                   |-- TDAgent (TD(lambda))         |
  |                                   |-- optional Plasticity (off)    |
  |                                   v                                |
  |  Bridge.readout_to_force -> ForceAssembler                         |
  |        f = alpha*force_scale*a - beta*grad(p) + gamma*(omega x u)  |
  |        |                                                           |
  |        v  (pending force applied on next tick)                     |
  |  LBMField (D3Q19 BGK) <----- ScalarField (upwind + diffusion)      |
  |        ^                              ^                            |
  |        | u(x,t)                       | source deposit / sink      |
  |  TracerSystem (x += u dt + sqrt(2Ddt) N)                           |
  |        |                                                           |
  |        +--> sink crossing delivery_threshold --> reward 1.0        |
  |                 --> BrainController.reinforce -> TD(lambda)        |
  |                                                                    |
  |  EventLog: run_start, field_tick, rendezvous, delivery,            |
  |            force_clamped, closed_loop, closed_loop_init, sample    |
  +--------------------------------------------------------------------+
```

Dependency direction:

```
adapters/*  ->  ports/  ->  core/
tools/*     ->  core
```

`core/` imports only the stdlib allow-list in `core/manifest.json` plus
`math` (platform libm) and `core.*`. It never imports adapters, ports, plugins,
bridges, network, display, `subprocess`, `os`, `time`, `random`, or
`secrets`. `tools/check_core_purity.py` AST-scans every `core/**/*.py`.

---

## 2. Configuration: schema v3

`core/config/schema.py` bumps `CURRENT_SCHEMA_VERSION` from 2 to 3. Migration
chains v0 -> v1 -> v2 -> v3, v1 -> v2 -> v3, and v2 -> v3 are recorded step by
step. Unknown keys, wrong types, booleans-as-ints, non-finite numbers, and
future versions fail with a typed `ConfigError`.

New sections in `params/fluidfly-1.0.json` (all disabled by default so Gate 1/2
behavior is preserved):

| Section | Fields |
|---|---|
| `agents` | `enabled`, `count`, `sense_radius_m` |
| `brain` | `enabled`, `backend`, `n_neurons`, `subsample`, `kc_cells`, `kc_k`, `clock_hz`, `decimation_ms`, `fan_in_normalization`, `plasticity_enabled`, `drive_gain` |
| `coupling` | `enabled`, `bridge`, `alpha`, `beta`, `gamma`, `sensory_gain`, `readout_gain`, `force_scale`, `max_force`, `reward_gamma`, `reward_lambda`, `reward_eta` |
| `scalar` | `enabled`, `source_cell`, `sink_cell`, `deposit_every`, `deposit_amount`, `delivery_threshold`, `decay_per_tick` |

Defaults: `agents.enabled=false`, `brain.enabled=false`, `coupling.enabled=false`,
`scalar.enabled=false`, `brain.backend="surrogate"`, `brain.clock_hz=240.0`,
`brain.fan_in_normalization="per_neuron"`, `brain.plasticity_enabled=false`,
`coupling.bridge="linear"`, `coupling.max_force=0.00025`.

`python scripts/gen_params_doc.py` generates `docs/PARAMETERS.md`; `--check`
fails CI if the doc is stale.

---

## 3. Tracers (`core/agents/tracers.py`)

`TracerSystem(count, bounds_m, rng)` creates `Tracer(id, x_m, y_m, z_m)`
positions uniformly in the periodic physical domain using only the `agents`
PCG64 stream.

Per tick:

```
u_phys = u_lat(cell) * dx_m / dt_s       # nearest lattice cell
x <- (x + u_phys*dt_s + sqrt(2*D*dt_s)*N(0,1)) mod bounds_m
```

- `dt_s` and `diffusion_m2_s` are validated finite and positive/non-negative.
- `centroid_m()`, `spread_m()`, and `last_mean_speed_m_s` are diagnostics.
- `state_dict()` returns `[[x,y,z], ...]`; `restore()` round-trips it.
- Tracers know nothing about brains, species, items, or genes. Reward is not
  computed here; the engine derives it from scalar sink delivery.

---

## 4. Advected command scalars (`core/scalar/field.py`)

`ScalarField(nx, ny, nz)` solves, in lattice units:

```
dc/dt + div(u*c) = D_lat * laplacian(c) - decay*c
D_lat = D_phys * dt_s / dx_m^2
```

- **Advection:** conservative first-order upwind face fluxes
  (`flux = u_face * upwind(c)`), so periodic mass is conserved to roundoff when
  decay is zero.
- **Diffusion:** 7-point central Laplacian.
- **Decay:** multiplicative `1 - decay_per_tick`.
- **Deposit:** `deposit(cell, amount)` rejects negative/non-finite amounts and
  out-of-range cells.
- **Mass:** `math.fsum`.
- **State:** little-endian float64 `state_bytes()`.

In the closed loop, the engine deposits `scalar.deposit_amount` at
`scalar.source_cell` every `scalar.deposit_every` ticks, steps the scalar field,
and measures the concentration at `scalar.sink_cell`. A sink increase of at
least `scalar.delivery_threshold` emits a `delivery` event with `reward=1.0` and
triggers `BrainController.reinforce(1.0, ...)`.

---

## 5. Brain (`core/brain/`)

### 5.1 Graph (`graph.py`)

`CSRGraph(n_neurons, indptr, indices, weights)` stores postsynaptic rows:
row `post` lists presynaptic indices and weights. It supports:

- `normalize_fan_in(target_sum=1.0)`: scales each postsynaptic row so
  `sum(|w|) == target_sum`; exposed as `brain.fan_in_normalization` =
  `per_neuron` or `none`.
- `shuffled_wiring(rng)`: degree-preserving shuffle (same in/out degree
  sequences), deterministic from the supplied stream.
- `uniform_random_graph(n_neurons, nnz, rng)`: same neuron/edge counts, random
  endpoints.
- `surrogate_graph(n_neurons, mean_degree, rng)`: synthetic degree-matched graph.
- `from_compiled_artifact(path)` / `load_compiled_artifact(path)`: reads
  `data/compile.py` shards (`neuron_ids.bin`, `csr_indptr.bin`,
  `csr_indices.bin`, `csr_data.bin`, little-endian int32/float32).
- `state_hash()`: SHA-256 over canonical graph state.

### 5.2 LIF population (`lif.py`)

`LIFNetwork(graph, LIFParams)` implements two explicit deterministic modes:

```
conductance (Shiu-style):  g <- g - dt/tau_syn*g;  v <- v + dt/tau_m*(v_rest - v + g)
current (Eon-bridge-style): g <- g - dt/tau_syn*g;  v <- v + dt/tau_m*(v_rest - v) + g
```

- `LIFParams` defaults follow Shiu et al. 2023: `dt=1/240 s`, `tau_m=20 ms`,
  `tau_syn=5 ms`, `v_rest=-52 mV`, `v_reset=-52 mV`, `v_threshold=-45 mV`,
  `refractory=2.2 ms`, `synaptic_gain_mv=8.0`, `drive_gain_mv=1.0`.
- A spike at `v >= threshold` resets `v` and `g`, sets a refractory deadline, and
  delivers `w_ij * synaptic_gain_mv` to postsynaptic conductances on the next
  step.
- Outgoing adjacency is prebuilt, so spike propagation is O(out-degree).
- All math is explicit arithmetic; no libm transcendentals in state-affecting
  paths.
- `state_dict()` / `restore()` cover `time_s`, `v`, `g`, `refractory_until`,
  `spike_counts`, `total_spikes`, `last_spikes`.

### 5.3 Substrate contract and four backends (`substrate.py`)

`NeuralSubstrate` is an ABC with `step(external_drive_mv_per_s)`, `rates_hz()`,
`spike_counts()`, `state_dict()`, `restore()`, `reset()`, plus `n_neurons` and
`total_spikes`.

| Backend | Class | Implementation |
|---|---|---|
| `surrogate` | `SurrogateSubstrate` | Synthetic degree-matched graph; zero downloads; default in tests. |
| `shiu` | `ShiuSubstrate` | Conductance-LIF reference on a CSR graph, fan-in normalized at load. |
| `full-cns` | `FullCNSSubstrate` | Subsampled CNS graph with `decimation_ms` (default 15 ms) and `clock_hz=240`; integrates the decimated window in stable sub-steps. |
| `eon-bridge` | `EonBridgeSubstrate` | Clean-room current-LIF bridge on the same CSR graph; parity-tested against `ShiuSubstrate`. The external GPL-2.0 Eon runner is never linked into core and can be attached behind an adapter/process boundary later. |

`BrainClock(clock_hz, sim_dt_s)` decouples the brain cadence from the sim tick:
`advance(sim_dt_s)` accumulates elapsed time and returns the number of
`1/clock_hz` brain steps due. Jitter in tick size cannot change the long-run
brain rate (tested at 240 Hz under jitter).

`make_substrate(backend, n_neurons, rng, graph=..., clock_hz=..., decimation_ms=...,
normalize_fan_in=...)` is the config-selected factory.

### 5.4 Subcircuits and `BrainController` (`circuits.py`)

`BrainController(substrate, rng, ...)` runs at the brain clock and combines:

- **`SparseKC`** — `kc_cells` Kenyon cells with Gaussian random projections over
  the 6 sensory features; each step keeps the top `kc_k` cells (ties break to
  lower index). Novelty is `1.0` on the first pattern, then
  `1 - Jaccard(active, previous)`.
- **Sensor-to-drive map** — a deterministic sparse matrix over the first
  `min(n_neurons, 64)` neurons, scaled by `brain.drive_gain * coupling.sensory_gain`
  (default `2000 mV/s` per weighted feature).
- **`DescendingReadout`** — linear map from population spike counts over elapsed
  brain time to a 3-vector `actuator` (scaled by `coupling.readout_gain`).
- **`CentralComplex`** — heading unit vector rotated by
  `actuator[0] * dt` using sub-stepped Euler + normalization; no libm trig calls.
- **`TDAgent`** — linear TD(lambda) value learner over `features + [novelty]`
  with eligibility traces; parameters from `coupling.reward_gamma`,
  `reward_lambda`, `reward_eta`. `reinforce(reward, next_features)` returns the
  TD error `delta`.
- **`Plasticity`** (optional, `brain.plasticity_enabled=false` by default) —
  trace-based synaptic update, explicitly non-biological when enabled.

`BrainController.step(features)` returns diagnostics
`{actuator, novelty, heading, spikes, value}`; `state_dict()` / `restore()`
cover the substrate, KC, heading, TD, and plasticity state.

### 5.5 Reproduction limits

- Simplified LIF, no neuromodulation, no hormones, no plasticity by default,
  no internal state beyond membrane/conductance/refractory, coarse loop, a
  fraction of descending neurons, near-decorative vision.
- The surrogate graph is synthetic; `full-cns` is connectome-constrained at
  best through compiled FlyWire shards.
- Never call the output an upload; say connectome-constrained.

---

## 6. Coupling (`core/coupling/`)

### 6.1 Bridges (`bridge.py`, X1–X3)

Selected by `coupling.bridge` (`linear` or `saturating`), parameterized by
`coupling.sensory_gain` and `coupling.readout_gain`:

| Mapping | linear | saturating |
|---|---|---|
| sensors `s` -> features `y` | `sensory_gain*s + bias` | `sensory_gain*s/(1+|s|) + bias` |
| readout `r` -> force command `a` | `readout_gain*r` | `readout_gain*r/(1+|r|)` |

`make_bridge(name, ...)` constructs the configured implementation; core never
hardcodes one.

### 6.2 Body force (`forces.py`, X2)

`ForceAssembler(alpha, beta, gamma, force_scale, max_force).assemble(field, actuator)`
returns per-cell lattice-unit force:

```
f = alpha*force_scale*a_desc - beta*grad(p) + gamma*(omega x u)
```

- `grad(p)` uses periodic central differences of the Jacobi pressure potential.
- `omega` is physical vorticity converted to lattice units with `dt_s`.
- Each component is clamped to `[-max_force, max_force]`; clamps are counted
  (`last_clamped`) and the engine publishes a `force_clamped` event. Never
  silent.

### 6.3 Engine sensors

`Engine._sensors()` returns six finite features:

```
[10*mean(ux), 10*mean(uy), 10*mean(uz),
 2*centroid_x/Lx - 1, 2*centroid_y/Ly - 1,
 spread_m / mean(Lx,Ly,Lz)]
```

The bridge maps them to features before the brain step.

---

## 7. Engine closed loop (`core/sim/engine.py`)

Gate 3 subsystems are constructed only when enabled in config:
`TracerSystem` (`agents` stream), `BrainController` + `BrainClock` (`brain`
stream), bridge + `ForceAssembler`, and `ScalarField`. A `closed_loop_init`
event records which parts are active. When all are disabled, Gate 1/2 event
structure and behavior are unchanged.

Per tick:

1. Increment tick; `LBMField.step(force=pending_force)` (pending force from the
   previous tick's brain output; `None` on the first tick).
2. Invariants (diffusion, CFL, mass drift) if enabled.
3. Q-criterion cores and diagnostics; `field_tick` event.
4. `rendezvous` events.
5. `_step_closed_loop()` if initialized:
   - tracers step with the `agents` stream;
   - scalar deposits at `source_cell` every `deposit_every` ticks, steps, and
     checks `sink_cell`; a sink increase `>= delivery_threshold` publishes
     `delivery` and calls `brain.reinforce(1.0, sensors)`;
   - `BrainClock.advance(dt_s)` gives due brain steps; each runs
     `BrainController.step(features)`; if any ran, the actuator is mapped
     through the bridge and `ForceAssembler` into `_pending_force` (applied next
     tick); `force_clamped` is published if clamping fired;
   - every `sample_every` ticks publishes `closed_loop` with centroid, spread,
     actuator, novelty, heading, spikes, value, brain_steps.
6. `sample` event every `sample_every` ticks.

`state_dict()` includes `tracers`, `brain`, `brain_clock`, `scalar_le_hex`, and
`pending_force` when present; `state_hash()` covers them.

---

## 8. Four-controller baseline table

`core/brain/baselines.py` implements four controllers behind one interface:

| Controller | Class | Notes |
|---|---|---|
| `connectome` | `ConnectomeController` | LIF on the real/synthetic CSR graph |
| `shuffled` | `ShuffledController` | Degree-matched shuffled wiring |
| `random` | `RandomController` | Uniform random graph, same neuron/edge counts |
| `mlp` | `MLPController` | Equal parameter count to the connectome controller |

`run_benchmark(...)` runs all four on identical stimuli; `format_benchmark_table`
prints all four columns and marks `LOSS` when the connectome loses to shuffled
wiring. `parity_check` measures eon-bridge vs shiu correlation.

Measured `tools/gate3_baselines.py` output:

```
benchmark seed=123 n=48 nnz=268 steps=40
controller      score   spikes   params
connectome     0.3333       78      268
shuffled       0.3333       78      268
random         0.3333       78      246
mlp            0.2500      160      268

benchmark seed=321 n=48 nnz=292 steps=40
connectome     0.1667       78      292
shuffled       0.1667       78      292
random         0.1667       78      272
mlp            0.0000      160      292

eon-bridge vs shiu parity correlation: 0.9906 (shiu_spikes=80, eon_spikes=84)
```

The honest reading: the connectome **ties** shuffled wiring on this small
scenario; the table reports it and no connectome advantage is claimed.

---

## 9. Determinism

- Partitioned PCG64 streams: `sim`, `agents`, `brain` (materialized only when
  their subsystem is enabled).
- No libm transcendentals in state-affecting paths; explicit arithmetic for LIF,
  heading rotation, and bridge saturation.
- `state_dict` covers field populations/pressure, RNG states, tracers, brain
  controller/substrate, brain clock, scalar field, and pending force.
- `tools/gate1_demo.py` and `tools/gate3_demo.py` run twin executions; Gate 3
  demo checks closed-loop stability and 240 Hz brain cadence.

---

## 10. Tests and commands

```bash
python scripts/ff.py test          # purity + 125 tests + gate1/gate3 demos + baselines + docs + size
python scripts/ff.py gate3         # gate3 demo + baselines
python tools/gate3_demo.py         # 60 s closed loop
python tools/gate3_baselines.py    # four-controller table + parity
python tools/check_core_purity.py  # core import allow-list gate
```

Gate 3 tests live in `tests/test_agents.py`, `tests/test_brain.py`,
`tests/test_coupling.py`, `tests/test_baselines.py` and cover config v3
validation/migration, tracer kinematics, scalar conservation/diffusion, LIF
determinism, fan-in normalization A/B, sparse KC novelty, heading, TD(lambda),
plasticity off by default, four backends and cross-tier consistency, 15 ms
decimation, 240 Hz jitter, bridge swapping, force assembly/clamps, closed-loop
60 s stability, brain-removal collapse, four-controller table/LOSS marking, and
eon-bridge/shiu parity.

---

## 11. Honest limits and next gate

- `eon-bridge` is currently a clean-room current-LIF bridge in core, not a
  subprocess wrapper around the GPL-2.0 Eon repository. The GPL source stays
  outside the import graph; attaching a real Eon process behind a process
  boundary remains a follow-up.
- The surrogate graph is synthetic; `full-cns` requires a compiled FlyWire CSR
  artifact (20k subsample tier tested when the bundle/artifact is present).
- The brain is a reduced LIF model: no neuromodulation, hormones, or biological
  plasticity; optional plasticity is non-biological.
- The connectome ties shuffled wiring on the current small baseline task; a
  harder task is needed before claiming any structural advantage.
- Gate 4 adds the input tape/replay, content-addressed snapshots, migrations,
  and metric sinks. Gate 5 adds ports and the four front-ends. Gate 6 adds
  plugins, the full CNS manifest entries, performance work, and release mode.
