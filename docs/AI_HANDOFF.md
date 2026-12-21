# FLUIDFLY — copy-paste handoff for another AI

> Paste the block below into another AI that needs to continue or integrate
> FLUIDFLY. It is self-contained and contains no secrets.

---

You are continuing **FLUIDFLY**, a deterministic, headless simulation engine.

**Repository:** https://github.com/BountyHunterCrypto/fluidfly
**Local checkout used for development:** `C:\Users\ryanm\OneDrive\Documents\Default Project\fluidfly`
**Language:** pure Python 3.11+ (stdlib + `math` only in `core/`).
**Current state:** Gates 1, 2, and 3 are implemented and tested (125 unit tests).
Gate 4 is next.

## What FLUIDFLY is

A deterministic, headless engine where:
- a transport fabric is governed by incompressible Navier-Stokes via D3Q19 BGK lattice Boltzmann;
- agents are Lagrangian tracers advected by the field;
- a connectome-constrained LIF brain with sparse Kenyon novelty, central-complex heading, TD(lambda) reward, and optional non-biological plasticity drives body forces and advected command scalars;
- commands travel as advected scalars rather than addressed packets;
- every consumer (headless, TUI, web dashboard, creature sim, notebook) arrives through an adapter;
- `core/` never knows how it is displayed.

**What it is not:** not a mind upload, not a validated biological emulation, not a network tool, not a game. Say **connectome-constrained**, never "uploaded fly" or "uploaded mind".

## The one rule (CI-enforced)

```
adapters/*  ->  ports/  ->  core/
```

`core/` may import only the stdlib allow-list in `core/manifest.json` plus
`math` and `core.*`. Forbidden in core: `ports`, `adapters`, `plugins`, UI,
HTTP/socket/urllib, `numpy/scipy/pandas`, `time`, `datetime`, `random`,
`secrets`, `subprocess`, `threading`, `multiprocessing`, `asyncio`, `os`,
`sys`, `logging`, `tkinter`, `curses`.

`python tools/check_core_purity.py` must pass. Subprocess/network/FS-heavy code
lives in `tools/` or `adapters/`, never in core.

## Non-negotiables

- Determinism is the product: same seed + same input tape => byte-identical
  event log and state hash. No ambient clock, no global mutable state, no OS
  entropy in simulation paths.
- Every simulation constant lives in `params/fluidfly-1.0.json`; unknown keys
  are typed errors. No inline magic numbers.
- Fail loud at boundaries: typed errors, no silent clamps; clamps are counted
  and logged as events (`force_clamped`, `viscosity_clamped`).
- No stubs, no placeholders, no pseudocode. Ship tested code.
- Never commit raw data or secrets. `bundle/`, `target/`, `logs/*`, and
  `artifacts/*` are gitignored. Storage ceilings: committed file <= 5 MB, repo
  <= 200 MB, LFS <= 900 MB, Release asset <= 2 GB/file.
- Every module README states its contract and what it must never do.
- Every source file starts with `# SPDX-License-Identifier: Apache-2.0`.
- DCO sign-off on commits (`git commit -s`).

## Repository map

```
core/
  math/rng.py          PCG64 XSL-RR streams, deterministic Gaussian, state snapshots
  config/schema.py     schema v3, strict validation, migration v0/v1/v2 -> v3
  record/event_log.py  canonical JSONL event log, SHA-256
  field/               D3Q19 BGK LBM, Guo forcing, Jacobi pressure, Q-criterion,
                       invariants, viscosity ramp (Gate 2)
  agents/tracers.py    TracerSystem: x += u dt + sqrt(2D dt) N(0,1), periodic wrap (Gate 3)
  scalar/field.py      ScalarField: conservative upwind advection + diffusion + decay (Gate 3)
  brain/
    graph.py           CSRGraph, fan-in normalization, shuffled/random rewiring,
                       surrogate graph, compiled-artifact loader
    lif.py             LIFNetwork (conductance/current modes), LIFParams, spike propagation
    substrate.py       NeuralSubstrate ABC, BrainClock (240 Hz), SurrogateSubstrate,
                       ShiuSubstrate, FullCNSSubstrate (15 ms decimation),
                       EonBridgeSubstrate (clean-room current-LIF), make_substrate
    circuits.py        SparseKC, CentralComplex, TDAgent, DescendingReadout, BrainController
    plasticity.py      optional trace-based plasticity (off by default, non-biological)
    baselines.py       connectome/shuffled/random/equal-param MLP controllers,
                       benchmark table with LOSS marks, eon/shiu parity check
  coupling/
    bridge.py          linear and saturating sensor/readout bridges
    forces.py          ForceAssembler: f = alpha*force_scale*a - beta*grad(p) + gamma*(omega x u)
  sim/engine.py        deterministic tick engine + event bus + optional Gate 3 closed loop
  manifest.json        core purity allow-list
tools/
  check_core_purity.py AST + manifest purity gate
  ci.py                local CI: purity, tests, gate1 demo, gate3 demo
  gate1_demo.py        Gate 1 determinism proof
  gate3_demo.py        Gate 3 closed-loop demo (60 s, 240 Hz brain cadence, CFL check)
  gate3_baselines.py   four-controller table + eon/shiu parity (R-track CI job)
params/fluidfly-1.0.json  schema v3, all Gate 3 features disabled by default
data/
  manifest.yaml        verified FlyWire v783 files + repos (stream, never committed)
  fetch.py             SHA-256 verified, resumable Range fetch, typed errors
  compile.py           deterministic FlyWire v783 -> CSR float32 shards, fan-in normalization
scripts/
  ff.py                cross-platform task runner (python scripts/ff.py test|demo|gate3|bundle|compile|size|clean-local)
  pull_core_bundle.py  cross-platform core-bundle puller (+ .ps1/.sh wrappers)
  gen_params_doc.py    generates docs/PARAMETERS.md from JSON
  size.py, clean_local.py
tests/                 unittest suite (125 tests at Gate 3)
docs/                  GATE3_SCHEME.md, AI_HANDOFF.md, GATE_REPORT.md, WORKLOG.md, PARAMETERS.md
GATES.md, GATE_STATUS.md, DETERMINISM.md  acceptance gates and honest status
```

## Current gate status

**Gate 1 — complete:** pure core, config validation/migration, partitioned
PCG64 RNG, canonical event log, empty-grid twin determinism, purity gate, CI.

**Gate 2 — complete:** D3Q19 BGK LBM, periodic streaming, Guo forcing, physical
viscosity conversion, hard invariants (CFL, diffusion number, mass drift) with
typed errors, vorticity/Q-criterion cores published as `rendezvous` events,
3D periodic Jacobi pressure with residual, bounded viscosity ramp with logged
clamps, `f=0` coast-to-dispersal survival.

**Gate 3 — complete (125 tests):**
- `core/agents`: `TracerSystem` advected/diffused with the `agents` stream,
  periodic domain, centroid/spread diagnostics, state round-trip.
- `core/scalar`: `ScalarField` conservative upwind advection, central diffusion,
  decay, deposits, canonical state bytes; sink crossing threshold produces
  `delivery` reward.
- `core/brain`: `CSRGraph` with per-neuron fan-in normalization and
  shuffled/random/surrogate graph generators; `LIFNetwork` with conductance and
  current modes; `NeuralSubstrate` ABC and four backends (`surrogate`, `shiu`,
  `full-cns`, `eon-bridge`); `BrainClock` fixed 240 Hz decoupled from sim tick;
  `SparseKC` k-of-n novelty; `CentralComplex` heading; `TDAgent` TD(lambda) with
  eligibility traces; `DescendingReadout`; optional `Plasticity` off by default.
- `core/coupling`: `linear`/`saturating` bridges, `ForceAssembler` with
  `f = alpha*force_scale*a - beta*grad(p) + gamma*(omega x u)`, force clamps
  logged as `force_clamped`.
- `core/sim/engine.py`: optional closed loop (tracers + brain + coupling +
  scalar), `closed_loop_init`, `delivery`, `closed_loop` events; all Gate 3
  features disabled by default so Gate 1/2 behavior is preserved.
- Four mandatory baselines (`connectome`, `shuffled`, `random`, `mlp`) with
  all four columns and honest LOSS marks. Current small benchmark: connectome
  ties shuffled; no connectome advantage claimed. eon-bridge/shiu parity
  correlation 0.9906.

**Gate 4 — next:** input tape/replay round-trip, content-addressed versioned
snapshots, snapshot reload hash equality, N-to-N+1 snapshot migration with
recorded diff, metric sinks/telemetry port, and baseline CI hardening.

**Gate 5 — planned:** ports + headless/TUI/web/creature adapters.
**Gate 6 — planned:** plugins, full CNS manifest entries (MaleCNS v1.0, BANC
v888), performance floor, `--commercial` mode, release docs.

## Config schema v3 (key fields, defaults)

```json
{
  "schema_version": 3,
  "seed": 42,
  "grid": {"nx": 6, "ny": 6, "nz": 6, "dx_m": 1.0},
  "time": {"dt_s": 0.05, "max_ticks": 1000, "sample_every": 10},
  "physics": {"tau": 0.62, "tau_min": 0.51, "tau_max": 2.0, "u_max_m_s": 1.0,
              "diffusion_m2_s": 0.01, "pressure_sweeps": 3, "q_threshold_s2": 0.004},
  "invariants": {"enabled": true, "mass_drift_tolerance": 1e-9},
  "agents": {"enabled": false, "count": 8, "sense_radius_m": 2.0},
  "brain": {"enabled": false, "backend": "surrogate", "n_neurons": 64, "subsample": 0,
            "kc_cells": 64, "kc_k": 6, "clock_hz": 240.0, "decimation_ms": 15.0,
            "fan_in_normalization": "per_neuron", "plasticity_enabled": false,
            "drive_gain": 2000.0},
  "coupling": {"enabled": false, "bridge": "linear", "alpha": 0.6, "beta": 0.35,
               "gamma": 0.25, "sensory_gain": 1.0, "readout_gain": 1.0,
               "force_scale": 0.0001, "max_force": 0.00025,
               "reward_gamma": 0.92, "reward_lambda": 0.9, "reward_eta": 0.01},
  "scalar": {"enabled": false, "source_cell": 0, "sink_cell": 5, "deposit_every": 20,
             "deposit_amount": 1.0, "delivery_threshold": 0.05, "decay_per_tick": 0.0}
}
```

Backends: `surrogate` | `shiu` | `full-cns` | `eon-bridge`.
Fan-in: `per_neuron` | `none`. Bridge: `linear` | `saturating`.
Gate 3 demo (`tools/gate3_demo.py`) builds its config by enabling agents, brain,
and coupling on top of `params/fluidfly-1.0.json`.

## Commands

```bash
# from repo root
python tools/check_core_purity.py
python -m unittest discover -s tests -v
python tools/gate1_demo.py
python tools/gate3_demo.py
python tools/gate3_baselines.py
python scripts/gen_params_doc.py --check
python scripts/size.py
python scripts/ff.py test          # all of the above gates + size
python scripts/ff.py gate3         # gate3 demo + baselines

# data bundle (gitignored, ~1.77 GB with repos)
python scripts/ff.py bundle --profile core
python scripts/ff.py compile --subset 20000
python scripts/ff.py clean-local -- --keep-bundle
```

## Data bundle and licenses

`bundle/` is gitignored scratch. Core profile:
- Eon `fly-brain` `2025_Connectivity_783.parquet` (100,804,642 bytes, SHA-256
  `efeb23fb...af0347`) and `2025_Completeness_783.csv` (3,465,987 bytes).
- Shiu `Drosophila_brain_model/Completeness_783.csv` (3,327,347 bytes).
- Zenodo 10676866 `proofread_connections_783.feather` (852,022,274 bytes,
  SHA-256 `24f960ae...37d3faf`) and `proofread_root_ids_783.npy` (1,114,168 bytes).
- FlyWire annotations TSV (31,720,298 bytes, SHA-256 `b214970b...683cd`).
- Repos: Eon `72b04ce` (GPL-2.0-or-later, never linked into core), Shiu
  `91bdd1e` (MIT).

Licenses: FlyWire v783 Zenodo records CC BY 4.0; FlyWire portal generally
CC BY-NC 4.0; MaleCNS v1.0 and BANC v888 CC BY 4.0; Eon GPL-2.0-or-later;
Shiu MIT; FlyGym/FlyBody/FlyControl Apache-2.0; Flyvis MIT.

## How to continue safely

1. Run `python scripts/ff.py test` before changing anything.
2. Keep `core/` pure. Put subprocess/network/file-system-heavy code in
   `tools/`, `bridges/`, or `adapters/`.
3. Keep Gate 1/2 defaults unchanged: with `agents.enabled=false`,
   `brain.enabled=false`, `coupling.enabled=false`, `scalar.enabled=false`, the
   engine must behave as Gate 2.
4. Add new tunables to `core/config/schema.py` (bump schema version + migration)
   and `params/fluidfly-1.0.json`; regenerate `docs/PARAMETERS.md`.
5. Write tests first for each gate criterion in `GATES.md`; report honest
   losses/ties in baseline tables.
6. Never describe the system as an upload, a mind, or a validated biological
   emulation. It is a connectome-constrained simulation.
7. Data: stream, verify SHA-256, compile, prune. Never commit raw tables.

## Immediate Gate 4 checklist

- [ ] Input tape: record every external input event; replay reproduces the
      event log byte-for-byte (D3).
- [ ] Content-addressed, versioned snapshots; reload hash matches (D5, D6).
- [ ] N-to-N+1 snapshot migration with recorded diff (D7).
- [ ] Metric sink / telemetry port with drop counting and non-blocking behavior.
- [ ] Update `GATES.md` / `GATE_STATUS.md`, `DETERMINISM.md`, `BENCH.md`,
      `CHANGELOG.md`, `docs/GATE_REPORT_GATE3.md`, and `docs/WORKLOG.md`; push
      and verify CI.

---

End of handoff.
