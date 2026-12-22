# FLUIDFLY — copy-paste handoff for another AI (updated through Gate 6 items 1-2)

> Paste the block below into another AI that needs to continue or integrate
> FLUIDFLY. It is self-contained and contains no secrets.

---

You are continuing **FLUIDFLY**, a deterministic, headless simulation engine.

**Repository:** https://github.com/BountyHunterCrypto/fluidfly
**Local checkout used for development:** `C:\Users\ryanm\OneDrive\Documents\Default Project\fluidfly`
**Language:** pure Python 3.11+ (stdlib + `math` only in `core/`).
**Current state:** Gates 1-5 are complete; Gate 6 hardening is complete except
external sign-offs (A7, S11, Z2) (199 unit tests; coverage core 91.97% / overall
88.47%; release `v0.6.3` published).
Gate 6 implemented: optional `plugins/` (economy, genetics, items, power,
reproduction, exploration, plus native tracer accelerator; E1-E11), verified
`full`-profile manifest entries for MaleCNS v1.0, BANC v888, FlyWire v783
harmonized synapse Parquet (`fafb_783_synapses.parquet`, 2.04 GB), and FlyWire
v783 skeleton table (`sk_lod1_783_healed_ds2.parquet`, 5.36 GB) (13 manifest
files total), `brain.full_cns_artifact` config loading of compiled CSR artifacts,
real 20k-neuron MaleCNS/BANC compiles, offline zipapp, native PyInstaller
executable, bit-identical native tracer kernel meeting Q4 (13-17.5M
tracer-steps/sec on repeated single-core runs; pure Python ~122k/s), coverage
gate, `--commercial` filter, attribution headers (L5), L3 boundary, S6 compile
resume, P9 degradation latency, Q5/S10/Z5/Z6, and `docs/COMPLETE_GUIDE.md` /
`docs/RESEARCH_NOTES.md`. Remaining: independent A7 sign-off, S11 service-account
scoping, Z2 fresh-reader sign-off, and optional canonical raw Zenodo
`flywire_synapses_783.feather` (9.49 GB) / MaleCNS `syn-points` (13.06 GB) /
BANC `synapses_v3_enriched.parquet` (19.73 GB) entries.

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
plugins/               OPTIONAL (never imported by core); core boots without it
  genetics.py          40-gene Genome (ranges, mutation, round-trip), PleiotropyTable,
                       plasticity_cost = coeff*sum(|delta|), plasticity_step
  items.py             40 force-term ItemSpecs, fluidfly-item-v1 wire format,
                       overlap_force_terms (additive/max/replace), apply_item_to_genome
  economy.py           CurrencyLedger (named faucets/sinks), AntiIdleFarm, Market
  power.py             5 POWER_TRACKS each with named HARD_COUNTERS, PowerSystem
  reproduction.py      CarryingCapacity (soft logistic + floor), Refugia, ExtinctionManager
  exploration.py       NoveltyExplorer (visit-count novelty, weighted neighbor choice)
  native_tracers.py    ctypes loader/wrapper for optional native/fast_tracers.{dll,so,dylib};
                       NativeTracerSystem is bit-identical to core TracerSystem
native/                fast_tracers.c (optional native kernel source; built libs gitignored)
tools/
  check_core_purity.py AST + manifest purity gate
  ci.py                local CI
  gate1_demo.py        Gate 1 determinism proof
  gate3_demo.py        Gate 3 closed-loop demo (60 s, 240 Hz cadence, CFL check)
  gate3_baselines.py   four-controller table + eon/shiu parity
  gate4_demo.py        tape replay + snapshot reload/continuation proof
  gate5_demo.py        port conformance + all five adapters from config
  gate6_plugins_demo.py E1-E11 plugin proof (prints GATE 6 PLUGINS OK)
  coverage_check.py    coverage.py floors: core >= 80%, overall >= 60%
  bench_tracers.py     pure Python + native tracer throughput; Q4 floor 1e6/s
  eon_bridge_server.py reference JSON-lines brain server
params/fluidfly-1.0.json  schema v3, Gate 3 features disabled by default,
                          brain.full_cns_artifact="" (optional)
data/                  manifest.yaml (11 files, 6 repos, per-entry retrieved),
                       fetch.py (verified resume), compile.py (CSR), manifest.py
scripts/               ff.py, pull_core_bundle.py, gen_params_doc.py, size.py,
                       clean_local.py, build_binary.py, build_native.py,
                       smoke_native.py, build_fast_tracers.py
fluidfly_cli.py        offline zipapp entry point (dist/fluidfly.pyz; version 0.6.3)
tests/                 unittest suite (199 tests; test_plugins.py 14, test_native_tracers.py 4)
docs/                  COMPLETE_GUIDE.md, RESEARCH_NOTES.md, GATE6_SCHEME.md,
                       GATE5_SCHEME.md, ADAPTERS.md, AI_HANDOFF.md, GATE3_SCHEME.md,
                       GATE_REPORT_GATE6.md, GATE_REPORT_GATE5.md,
                       GATE_REPORT_GATE4.md, GATE_REPORT_GATE3.md, GATE_REPORT.md,
                       WORKLOG.md, PARAMETERS.md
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

**Gate 5 - complete:** ports (renderer, input, clock, content pack, storage,
metric sinks) with two or more implementations each and conformance kit;
adapters headless, TUI, web dashboard, creature sim, notebook; launcher
`python -m adapters <name>`; `docs/ADAPTERS.md`; `tools/gate5_demo.py`.

**Gate 6 - hardening complete except external sign-offs A7/S11/Z2 (199 tests; release v0.6.3):**
- **Plugins (items 1, E1-E11) - done:** `plugins/{genetics,items,economy,power,
  reproduction,exploration}.py`, `tests/test_plugins.py` (14 tests),
  `tools/gate6_plugins_demo.py`, `scripts/ff.py gate6`, `make gate6`, PR step.
  Adapter `adapters/game/creature_sim.py` keeps its own minimal E3-E11 contracts.
- **Full CNS data (item 2) - complete for verified tables:** `full`-profile
  manifest entries with verified SHA-256, size, CC-BY-4.0, and per-entry
  `retrieved` date for `malecns_v1_0_connectome_weights`,
  `malecns_v1_0_annotations`, `malecns_v1_0_neurotransmitters`,
  `banc_v888_meta`, `banc_v888_edgelist_v3`,
  `flywire_v783_compiled_synapses` (`fafb_783_synapses.parquet`, 2,043,922,885
  bytes, verified 2026-12-22), and `flywire_v783_skeletons`
  (`sk_lod1_783_healed_ds2.parquet`, 5,355,543,468 bytes, verified 2026-12-22).
  `retrieved` is required for every file/repo entry. The `full` profile was
  pulled end to end for the 11 files then listed (all cached + SHA-256 verified);
  `data/compile.py` supports `--input-format arrow-malecns|arrow-banc`; real
  20k-neuron shards compiled deterministically: BANC 125,750 nnz / 334.07x /
  artifact `6f0c8d8e...`, MaleCNS 2,549,551 nnz / 51.64x / artifact
  `15e0d4da...`, both load and run in `full-cns`. The FlyWire synapse/skeleton
  tables are hash-verified in the manifest (not yet compiled). Canonical raw
  Zenodo `flywire_synapses_783.feather` (9.49 GB), MaleCNS `syn-points`
  (13.06 GB), and BANC `synapses_v3_enriched.parquet` (19.73 GB) remain
  unlisted.
- **`brain.full_cns_artifact` - done:** optional schema-v3 string (default "");
  only valid with `backend: "full-cns"`; `Engine` loads compiled CSR shard 0 via
  `load_compiled_artifact`; missing path raises `FileNotFoundError`.
  `tests/test_brain.py::test_engine_full_cns_loads_artifact_from_config`,
  `tests/test_config.py`.
- **Also shipped:** offline zipapp (`scripts/build_binary.py`, `dist/fluidfly.pyz`,
  `fluidfly_cli.py`, `make binary`); native PyInstaller executable
  (`scripts/build_native.py`, `scripts/smoke_native.py`, `make native`; verified
  Windows onefile, CI `native-binary` matrix Ubuntu/Windows/macOS); native tracer
  kernel (`native/fast_tracers.c`, `scripts/build_fast_tracers.py`,
  `plugins/native_tracers.py`, `tests/test_native_tracers.py`, `make native-kernel`;
  bit-identical to Python reference, **13-17.5M tracer-steps/sec** on repeated
  single-core runs, initial 5.77M/s under load; Q4 floor PASS; CI `native-kernel`
  job); coverage gate (`tools/coverage_check.py`, measured core 91.97% /
  overall 88.47%); `--commercial` filter in `data/manifest.py`/`data/compile.py`;
  CC BY attribution in README, compiled artifacts, `run_start` event data,
  snapshot v2 wrappers, and metric sinks (stdout/CSV/JSONL/Parquet; L5 PASS);
  L3 zipapp package-boundary assertion (`tests/test_binary.py`); S6 compile
  resume (`data/compile.py --resume`, `tests/test_compile.py`); P9 degradation
  latency probe (`tools/bench_degradation.py`, `tests/test_degradation.py`;
  7/8/9/16 ticks to 0.2 m for tau 0.51/0.55/0.62/0.80); tracer benchmark
  (`tools/bench_tracers.py`, pure Python ~122k/s fallback).
- **Remaining:** FlyWire synapse/skeleton verified manifest entries,
  five-consecutive-run CI evidence, observed weekly verify run, service-account
  scoping, independent A7 check. Release tag `v0.6.3` + assets, Z5 experimental
  marking, Z6 changelog/tag, Q2 docstring audit + `docs/API_REFERENCE.md`, and
  `docs.yml`/`release.yml` workflows are done.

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
            "full_cns_artifact": "", "kc_cells": 64, "kc_k": 6, "clock_hz": 240.0,
            "decimation_ms": 15.0, "fan_in_normalization": "per_neuron",
            "plasticity_enabled": false, "drive_gain": 2000.0},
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
python tools/gate6_plugins_demo.py # E1-E11 plugin proof -> GATE 6 PLUGINS OK
python scripts/ff.py test          # purity + 199 tests + all gate demos + size
python scripts/ff.py gate5         # Gate 5 ports + adapters demo
python scripts/ff.py gate6         # Gate 6 plugins demo
python scripts/ff.py coverage      # coverage.py floors (needs coverage installed)
python scripts/ff.py binary        # build dist/fluidfly.pyz offline (version 0.6.3)
python scripts/ff.py native        # PyInstaller native exe (needs pyinstaller)
python scripts/ff.py native-kernel # build native tracer lib (needs ziglang/gcc/clang)
python scripts/ff.py bench         # Q4 benchmark: exits 0 with native kernel
python scripts/gen_params_doc.py --check
python scripts/size.py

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

Full profile additions in `data/manifest.yaml` (verified 2026-12-21, all
CC-BY-4.0, per-entry `retrieved: "2026-12-21"`, `tier: stream`,
`profiles: [full]`):
- `malecns_v1_0_connectome_weights` (1,051,241,946 bytes, SHA-256
  `e35da783...a56afc1`), `malecns_v1_0_annotations` (14,483,314 bytes,
  `2177e246...a9a3b2`), `malecns_v1_0_neurotransmitters` (43,282,834 bytes,
  `95c92892...879621`).
- `banc_v888_meta` (57,550,730 bytes, `60a7c225...d6265f`),
  `banc_v888_edgelist_v3` (359,161,658 bytes, `8c296e94...4be64b`).
- FlyWire v783 verified 2026-12-22: `flywire_v783_compiled_synapses`
  (`fafb_783_synapses.parquet`, 2,043,922,885 bytes, `9cb571e0...12f2230`) and
  `flywire_v783_skeletons` (`sk_lod1_783_healed_ds2.parquet`, 5,355,543,468
  bytes; see manifest/PROVENANCE for full SHA-256).
- Pending/optional (not in manifest; no complete verified stream): canonical
  raw Zenodo `flywire_synapses_783.feather` (9.49 GB), MaleCNS `syn-points`
  (13.06 GB), and BANC v888 `synapses_v3_enriched.parquet` (19.73 GB).

Licenses: FlyWire v783 Zenodo records 10676866/10877326 CC BY 4.0; FlyWire
portal generally CC BY-NC 4.0 (refused by `--commercial`); MaleCNS v1.0 and
BANC v888 CC BY 4.0; Eon GPL-2.0-or-later; Shiu MIT;
FlyGym/FlyBody/FlyControl Apache-2.0; Flyvis MIT.

## How to continue safely

1. Run `python scripts/ff.py test` before changing anything.
2. Keep `core/` pure. Put subprocess/network/file-system/terminal/HTTP concerns
   in `tools/`, `ports/`, or `adapters/`.
3. Keep Gate 1/2 defaults unchanged: with `agents.enabled=false`,
   `brain.enabled=false`, `coupling.enabled=false`, `scalar.enabled=false`, the
   engine must behave as Gate 2.
4. Add new tunables to `core/config/schema.py` (bump schema version + migration,
   or add an optional key with a default) and `params/fluidfly-1.0.json`;
   regenerate `docs/PARAMETERS.md`.
5. Write tests first for each gate criterion in `GATES.md`; report honest
   losses/ties in baseline tables.
6. Never describe the system as an upload, a mind, or a validated biological
   emulation. It is a connectome-constrained simulation.
7. Data: stream, verify SHA-256, compile, prune. Never commit raw tables.
8. Add adapters without core edits: implement ports, run the conformance kit,
   follow `docs/ADAPTERS.md`.

## Immediate Gate 6 checklist

- [x] Plugins under `plugins/`: economy (named faucets/sinks, anti-idle-farm,
      40-item force-term market), genetics (40 genes, ranges, mutation kernel,
      pleiotropy, delta-scaled plasticity), items (wire format + overlap rule,
      genome-editing pickup, no inventory), power (five tracks + hard counters),
      reproduction (soft carrying capacity + refugia + extinction), exploration
      (novelty signal, no waypoints) (E3-E11).
- [x] Core boots and runs with plugins absent (E1); no dinosaur/item/gene
      identifiers in core (E2).
- [x] Full data manifest: MaleCNS v1.0, BANC v888, FlyWire v783 harmonized
      synapse Parquet, and FlyWire v783 skeleton table entries are verified and
      in the manifest with per-entry `retrieved` dates (13 files total); compile
      adapters are written (`arrow-malecns`, `arrow-banc`) and real 20k shards
      compile deterministically; `full` profile pulled end to end for the 11
      files then listed. Canonical raw Zenodo synapse Feather and per-synapse
      point tables remain optional/unlisted.
- [x] Performance: 1e6 tracer-steps/sec floor met with the bit-identical native
      kernel (13-17.5M/s repeated runs; initial 5.77M/s under load; pure Python
      fallback ~122k/s), recorded in BENCH.md; CI native-kernel job gates it.
- [x] `--commercial` mode refuses CC BY-NC entries; CC BY attribution in README,
      compiled artifacts, `run_start` events, snapshots, and metric sinks (L5);
      coverage tooling (core 91.97%, overall 88.47%); offline zipapp; native
      PyInstaller executable + CI native-binary matrix.
- [x] L3 GPL boundary assertion, S6 compile resume, P9 degradation latency
      probe, L5 attribution headers.
- [ ] 5-run workflow evidence; observed weekly verify; independent A7
      verification. (Release tag `v0.6.3` + assets, Z5 experimental marking,
      Z6, and Q2 are done; MSI/PKG/DEB installers remain experimental.)
- [x] Update GATES.md/GATE_STATUS.md/DETERMINISM.md/BENCH.md/CHANGELOG.md/
      docs/GATE_REPORT_GATE6.md/docs/WORKLOG.md/docs/AI_HANDOFF.md/
      docs/GATE6_SCHEME.md; push and verify CI.

Read `docs/GATE6_SCHEME.md`, `docs/GATE5_SCHEME.md`, `docs/ADAPTERS.md`,
`docs/GATE3_SCHEME.md`, and `docs/AI_HANDOFF.md` for the full detail.

---

End of handoff.
