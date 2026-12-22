# FLUIDFLY architecture

## The one rule

```
adapters/*  ->  ports/  ->  core/
```

Arrows point inward. `core/` is a pure Python package whose only allowed external imports are listed in `core/manifest.json` (standard library plus `math`, the platform libm binding). It must never import `ports`, `adapters`, `plugins`, `tkinter`, `curses`, `http`, `socket`, `urllib`, `numpy`, `scipy`, `pandas`, `time`, `datetime`, `random`, `secrets`, `subprocess`, `threading`, or `os`. `tools/check_core_purity.py` AST-scans every `core/**/*.py` and CI fails on any violation.

## Layers

| Layer | Path | May depend on | Must never do |
|---|---|---|---|
| Core | `core/` | allowed stdlib + `math` + `core.*` | Know about display, input devices, HTTP, plugins, wall-clock time, or global mutable state |
| Params | `params/` | — | Contain inline simulation magic numbers |
| Tools | `tools/` | core public API + stdlib | Be imported by core |
| Plugins | `plugins/` | core public API + optional `ctypes` native kernel | Be required by core; core boots with the directory absent |
| Native kernel | `native/` | C source only; built libs loaded by `plugins/native_tracers.py` | Be imported or linked by core; commit built binaries |
| Ports | `ports/` | core | Contain simulation rules; core never imports ports |
| Adapters | `adapters/` | ports + core public types | Require core edits to be added; call renderers inside ticks |
| Data plane | `data/`, `scripts/` | Python stdlib (+ optional `pyarrow`, optional PyInstaller/ziglang for builds) | Put raw source tables in git, Drive, or Kaggle |
| Notebooks | `notebooks/` | Colab/Kaggle + repo scripts | Store raw tables persistently; always prune the stream cache |

## Core modules (Gate 2)

| Module | Path | Contract | Must never |
|---|---|---|---|
| `math` | `core/math/rng.py` | Partitioned PCG64 streams derived from one master seed; deterministic `math`-based Gaussian; state snapshot/round-trip; bounded helpers. | Use `random`, `secrets`, OS entropy, thread-local state, or let one stream perturb another. |
| `config` | `core/config/schema.py` | Versioned schema v3 (`params/fluidfly-1.0.json`), strict typed errors for unknown/missing keys, wrong types, booleans-as-ints, non-finite numbers, `tau <= 0.5`, `tau` outside `[tau_min, tau_max]`, CFL > 1, diffusion number > 1/6, future versions; forward migration v0/v1/v2 -> v3 without mutating input. | Silently clamp a bad value, accept an unknown schema version, or hardcode tunables. |
| `record` | `core/record/` | Gate 4: canonical event log, timestamped input tape/replay, content-addressed snapshots (v2 + migration), bounded metric queue with drop counter. | Write to a terminal, silently drop samples, skip hash checks, or include wall-clock timestamps. |
| `field` | `core/field/{grid,lbm,invariants}.py` | Validated grid; D3Q19 LBM with BGK collision and periodic streaming; optional Guo forcing; `nu_lat = cs^2 (tau - 0.5)`, `cs^2 = 1/3`; hard invariants (CFL, diffusion number, mass drift) raising typed errors; vorticity, Q-criterion cores, 3D periodic Jacobi pressure with residual; viscosity ramp. | Read display state, silently clamp, or swallow an invariant violation. |
| `sim` | `core/sim/{engine,bus}.py` | Deterministic tick engine; fixed per-tick phase order; event bus backed by the canonical log; diagnostics; state dict and SHA-256 state hash; no ambient clock. | Read wall-clock time, call adapters, or hide a clamp. |
| `brain` | `core/brain/` | Gate 3 implemented: `NeuralSubstrate` + four backends (surrogate, shiu, full-cns, eon-bridge), LIF, sparse KC novelty, heading, TD(lambda), plasticity off by default, baselines. | Pretend a surrogate is a fly brain; hide clamps; call output an upload. |
| `agents` | `core/agents/` | Gate 3 implemented: Lagrangian tracers, advection/diffusion with the `agents` RNG stream, periodic physical domain, state round-trip. | Advect without a field or use another subsystem's RNG stream. |
| `coupling` | `core/coupling/` | Gate 3 implemented: linear/saturating bridge selected by config, parameterized force assembly `alpha*a_desc - beta*grad(p) + gamma*(omega x u)`, counted clamps. | Encode unverified biological motor hierarchy claims; hide clamps. |
| `scalar` | `core/scalar/` | Gate 3 implemented: conservative upwind advection-diffusion of command scalars, deposits, decay, delivery detection. | Silently wrap indices or accept non-finite deposits. |

## Determinism

A run is a pure function of:

1. the versioned parameter file (validated, canonicalised into the `run_start` event);
2. the master seed (partitioned into independent named streams);
3. the external input tape (Gate 4 records every event; Gate 2 takes a constant sensory frame);
4. the engine version.

Rules:

- No ambient clock in simulation logic. `Engine` advances by integer ticks and owns its state.
- No global mutable state, singletons, or shared RNG.
- Event log uses a canonical encoding and IEEE-754 bit patterns; no timestamps.
- Every clamp is logged as an event; invariant violations raise typed errors.
- State snapshots are JSON-safe with hex-encoded little-endian arrays and RNG states, hashed with SHA-256.

Gate 1 proof: two seed-42 rest-grid runs produce byte-identical event logs and identical state hashes (`tools/gate1_demo.py`).

## Gate plan and status

| Gate | Scope | Status |
|---|---|---|
| 1 | Skeleton, purity gate, config schema + migration, partitioned RNG, canonical event log, empty-grid determinism | **Complete** |
| 2 | D3Q19 BGK field, Guo forcing, Jacobi pressure, CFL/diffusion/mass invariants, Q-criterion rendezvous events, viscosity-ramp degradation, `f=0` survival | **Complete** |
| 3 | Tracers, `NeuralSubstrate` backends (surrogate, shiu, full-cns, eon-bridge), coupling, reward, TD/eligibility traces, baselines | **Complete** |
| 4 | Record/replay, input tape, snapshots, migrations, metric sinks | **Complete** |
| 5 | Ports + adapters: headless, TUI, web dashboard, creature sim, notebook | **Complete** |
| 6 | Plugins, four-controller baseline table, full data plane, performance floor, license/provenance | **Hardening complete; external sign-offs A7/S11/Z2 pending** |

Gates 1-5 are complete: field, agents/brain/coupling/scalar, replay/snapshots/metrics, and ports/adapters (headless, TUI, web dashboard, creature sim, notebook). Gate 6 hardening is complete: optional `plugins/` (economy, genetics, items, power, reproduction, exploration, native tracer accelerator; E1-E11), verified `full`-profile manifest entries for MaleCNS v1.0, BANC v888, FlyWire v783 harmonized synapse Parquet, and FlyWire v783 skeleton table (13 manifest files), real 20k-neuron MaleCNS/BANC compiles, `brain.full_cns_artifact`, zipapp + native PyInstaller executable, bit-identical native tracer kernel meeting Q4 (13-17.5M/s vs 1e6/s floor), coverage gate, `--commercial` filter, attribution headers, L3/L5/S6/P9/Q2/Q5/S10/Z5/Z6, and release `v0.6.3`. External sign-offs A7/S11/Z2 remain pending; see `GATE_STATUS.md`, `docs/GATE6_SCHEME.md`, and `docs/GATE_REPORT_GATE6.md`.
