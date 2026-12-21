# FLUIDFLY — copy-paste handoff for another AI (updated through Gate 5)

> Paste the block below into another AI that needs to continue or integrate
> FLUIDFLY. It is self-contained and contains no secrets.

---

You are continuing **FLUIDFLY**, a deterministic, headless simulation engine.

**Repository:** https://github.com/BountyHunterCrypto/fluidfly
**Local checkout used for development:** `C:\Users\ryanm\OneDrive\Documents\Default Project\fluidfly`
**Language:** pure Python 3.11+ (stdlib + `math` only in `core/`).
**Current state:** Gates 1–5 are implemented and tested (159 unit tests).
**Gate 6 is next** (plugins/economy/evolution, full CNS data, performance, release).

## What FLUIDFLY is

A deterministic, headless engine where:
- a transport fabric is governed by incompressible Navier-Stokes via D3Q19 BGK lattice Boltzmann;
- agents are Lagrangian tracers advected by the field;
- a connectome-constrained LIF brain (four swappable backends, sparse Kenyon novelty, central-complex heading, TD(lambda) reward, optional non-biological plasticity) drives body forces and advected command scalars;
- commands travel as advected scalars rather than addressed packets;
- every consumer (headless, TUI, web dashboard, creature sim, notebook) arrives through an adapter over ports;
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
  record/              event_log.py, tape.py (input tape), snapshot.py
                       (content-addressed v2 + migration), metrics.py (bounded queue)
  field/               D3Q19 BGK LBM, Guo forcing, Jacobi pressure, Q-criterion,
                       invariants, viscosity ramp (Gate 2)
  agents/tracers.py    TracerSystem: x += u dt + sqrt(2D dt) N(0,1), periodic wrap (Gate 3)
  scalar/field.py      ScalarField: conservative upwind advection + diffusion + decay (Gate 3)
  brain/
    graph.py           CSRGraph, fan-in normalization, shuffled/random rewiring,
                       surrogate graph, compiled-artifact loader
    lif.py             LIFNetwork (conductance/current modes), LIFParams
    substrate.py       NeuralSubstrate ABC, BrainClock (240 Hz), Surrogate/Shiu/
                       FullCNS/EonBridge substrates, make_substrate
    circuits.py        SparseKC, CentralComplex, TDAgent, DescendingReadout, BrainController
    plasticity.py      optional trace-based plasticity (off by default, non-biological)
    baselines.py       connectome/shuffled/random/equal-param MLP, table + parity
  coupling/
    bridge.py          linear and saturating sensor/readout bridges
    forces.py          ForceAssembler: f = alpha*force_scale*a - beta*grad(p) + gamma*(omega x u)
  sim/engine.py        deterministic tick engine + event bus + optional closed loop +
                       tape recording/replay + snapshot restore
  manifest.json        core purity allow-list
ports/
  renderer.py          Frame, Renderer, NullRenderer, TextRenderer, CanvasRenderer
  input.py             InputEvent, NullInput, ScriptedInput, TapeInput
  clock.py             Clock, FixedClock, SteppingClock
  content_pack.py      ContentPack, StaticContentPack, MemoryContentPack
  storage.py           Storage, MemoryStorage, FileStorage
  metric_sinks.py      null/memory/stdout/CSV/JSONL/optional Parquet sinks
  conformance.py       check_renderer/input/clock/content_pack/storage/metric_sink
adapters/
  common.py            load_adapter_config, closed_loop_config, build_frame, frame_to_dict
  __main__.py          python -m adapters <headless|tui|web|game|notebook>
  headless/            scenario runner: config, tape, event log, snapshot, exit codes
  tui/                 ASCII density heatmap + metrics + log pane
  web/                 stdlib HTTP dashboard: Re, nu, rendezvous rate, latency
                       histogram, reward, live log, field canvas, replay scrubber
  game/                creature sim: 40-gene genomes, bodies, metabolism, market,
                       terrain exploration, player-driven plasticity cost
  notebook/            Markdown renderer; fifth-adapter worked example
tools/
  check_core_purity.py AST + manifest purity gate
  ci.py                local CI
  gate1_demo.py        Gate 1 determinism proof
  gate3_demo.py        Gate 3 closed-loop demo (60 s, 240 Hz cadence, CFL check)
  gate3_baselines.py   four-controller table + eon/shiu parity
  gate4_demo.py        tape replay + snapshot reload/continuation proof
  gate5_demo.py        port conformance + all five adapters from config
  eon_bridge_server.py reference JSON-lines brain server
params/fluidfly-1.0.json  schema v3, all Gate 3 features disabled by default
data/                  manifest.yaml, fetch.py (verified resume), compile.py (CSR)
scripts/               ff.py, pull_core_bundle.py, gen_params_doc.py, size.py, clean_local.py
tests/                 unittest suite (159 tests at Gate 5)
docs/                  GATE5_SCHEME.md, ADAPTERS.md, AI_HANDOFF.md, GATE3_SCHEME.md,
                       GATE_REPORT_GATE5.md, GATE_REPORT_GATE4.md, GATE_REPORT_GATE3.md,
                       GATE_REPORT.md, WORKLOG.md, PARAMETERS.md
GATES.md, GATE_STATUS.md, DETERMINISM.md  acceptance gates and honest status
```

## Gate status

**Gate 1 — complete:** pure core, config validation/migration, partitioned PCG64
RNG, canonical event log, empty-grid twin determinism, purity gate, CI.

**Gate 2 — complete:** D3Q19 BGK LBM, periodic streaming, Guo forcing, physical
viscosity conversion, hard invariants (CFL, diffusion number, mass drift) with
typed errors, vorticity/Q-criterion cores as `rendezvous` events, 3D periodic
Jacobi pressure with residual, bounded viscosity ramp with logged clamps,
`f=0` coast-to-dispersal survival.

**Gate 3 — complete:** tracers, advected command scalars, CSR graph + fan-in
normalization, conductance/current LIF, `NeuralSubstrate` ABC + four backends
(`surrogate`, `shiu`, `full-cns`, `eon-bridge`), `BrainClock` 240 Hz decoupled
from tick, `SparseKC` k-of-n novelty, `CentralComplex` heading, `TDAgent`
TD(lambda) with eligibility traces, `DescendingReadout`, optional `Plasticity`
off by default, linear/saturating bridges, `ForceAssembler` with logged clamps,
closed-loop engine integration (disabled by default), four mandatory baselines
(connectome, shuffled, random, equal-parameter MLP) with honest LOSS marks and
eon/shiu parity 0.9906.

**Gate 4 — complete:** `core/record/tape.py` timestamped input tape with
byte-identical replay; `core/record/snapshot.py` content-addressed v2 snapshots,
v0/v1 migration, reload hash verification, exact continuation; `core/record/metrics.py`
bounded non-blocking queue with drop counter; `ports/metric_sinks.py`; engine
supports `record_inputs=True`, `tape=...`, `queue_input`, `restore_state_dict`.

**Gate 5 — complete:** ports (renderer, input, clock, content pack, storage,
metric sinks) with two or more implementations each and conformance kit;
adapters headless, TUI, web dashboard, creature sim, notebook; launcher
`python -m adapters <name>`; `docs/ADAPTERS.md`; `tools/gate5_demo.py`.
Current test suite: **159 tests**.

**Gate 6 — next:** plugins (economy, genetics, reproduction/carrying capacity,
five power tracks, curiosity exploration, item collection, extinction/refugia;
E3–E11), full CNS manifest entries (MaleCNS v1.0, BANC v888, synapse/skeleton
tables) with verified SHA-256, full-cns artifact selection in config,
performance floor (1e6 tracer-steps/sec or explicit optimized backend),
`--commercial` mode, CC BY attribution in exported artifacts, coverage tooling,
installers/tags, five-consecutive-run workflow evidence, independent A7 check.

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

## Commands

```bash
# from repo root
python tools/check_core_purity.py
python -m unittest discover -s tests -v
python tools/gate1_demo.py
python tools/gate3_demo.py
python tools/gate3_baselines.py
python tools/gate4_demo.py
python tools/gate5_demo.py
python scripts/gen_params_doc.py --check
python scripts/size.py
python scripts/ff.py test          # all of the above + size
python scripts/ff.py gate5         # Gate 5 ports + adapters demo

# adapters (all launch from config, no rebuild)
python -m adapters headless --config params/fluidfly-1.0.json --ticks 200 --out artifacts/run.jsonl
python -m adapters tui      --config params/fluidfly-1.0.json --ticks 100 --every 20
python -m adapters web      --config params/fluidfly-1.0.json --port 8000 --ticks 60
python -m adapters game     --config params/fluidfly-1.0.json --seed 42 --ticks 200
python -m adapters notebook --config params/fluidfly-1.0.json --ticks 50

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
2. Keep `core/` pure. Put subprocess/network/file-system/terminal/HTTP concerns
   in `tools/`, `ports/`, or `adapters/`.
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
8. Add adapters without core edits: implement ports, run the conformance kit,
   follow `docs/ADAPTERS.md`.

## Immediate Gate 6 checklist

- [ ] Plugins under `plugins/`: economy (currency, faucets, sinks, 40-item
      force-term catalog, market), genetics (40 genes, ranges, mutation kernel,
      pleiotropy, plasticity cost scaling with delta), reproduction/carrying
      capacity, five power tracks with counters, curiosity exploration wired to
      novelty, item collection editing genome, extinction/refugia (E3–E11).
- [ ] Core boots and runs with plugins absent (E1); no dinosaur/item/gene
      identifiers in core (E2).
- [ ] Full data manifest: MaleCNS v1.0, BANC v888, FlyWire synapse/skeleton
      entries with verified SHA-256 and licenses; full-cns artifact path in
      config; compile job updates.
- [ ] Performance: 1e6 tracer-steps/sec floor or an explicit optimized backend;
      update BENCH.md with measured numbers.
- [ ] `--commercial` mode refuses CC BY-NC entries; CC BY attribution in
      exported artifacts; coverage tooling; installers/tags; 5-run workflow
      evidence; independent A7 verification.
- [ ] Update GATES.md/GATE_STATUS.md/DETERMINISM.md/BENCH.md/CHANGELOG.md/
      docs/GATE_REPORT_GATE6.md/docs/WORKLOG.md/docs/AI_HANDOFF.md; push and
      verify CI.

Read `docs/GATE5_SCHEME.md`, `docs/ADAPTERS.md`, `docs/GATE3_SCHEME.md`, and
`docs/AI_HANDOFF.md` for the full detail.

---

End of handoff.
