# FLUIDFLY

**A deterministic, headless simulation engine where a transport fabric is governed by incompressible Navier–Stokes, agents are Lagrangian tracers steered by a real insect connectome, and commands travel as advected scalars rather than addressed packets.**

The engine knows nothing about how it is displayed. Every consumer arrives through an adapter.

> **Current status: Gates 1-5 complete; Gate 6 hardening complete except external sign-offs; release `v0.6.3` is published with zipapp + Linux/Windows/macOS native executables; the `full` data profile (FlyWire v783 + MaleCNS v1.0 + BANC v888) was pulled end to end and real 20k-neuron MaleCNS/BANC shards compiled deterministically.** The pure-Python core builds a deterministic D3Q19 BGK lattice-Boltzmann field with hard invariants, Jacobi pressure sweeps, Q-criterion rendezvous events, and a bounded viscosity-degradation ramp. Gate 3 adds tracers, a connectome-constrained LIF brain with four backends, coupling, scalar commands, and four baselines. Gate 4 adds input-tape replay, content-addressed snapshots, and bounded metric sinks. Gate 5 adds ports with conformance tests and five config-launched adapters: headless, TUI, web dashboard, creature sim, and notebook. Gate 6 adds the optional `plugins/` layer (economy, 40-gene genetics, items as force terms, power tracks, reproduction, novelty exploration, extinction/refugia; E1-E11), verified `full`-profile manifest entries for MaleCNS v1.0 and BANC v888 (including FlyWire v783 harmonized synapse Parquet and skeleton table), `brain.full_cns_artifact` config loading, an offline zipapp **and** a native PyInstaller executable, a coverage gate (core 91.97%, overall 88.47%), `--commercial` license filter, CC BY attribution headers, and a bit-identical native tracer kernel meeting the 1e6 tracer-steps/sec floor (**13-17.5M/s latest repeated runs; initial run 5.77M/s under load**; pure-Python fallback ~122k/s). Remaining items are explicit in [GATE_STATUS.md](GATE_STATUS.md): independent A7 sign-off, S11 service-account scoping, fresh-reader Z2 sign-off, and optional canonical raw Zenodo synapse / per-synapse point tables. See [docs/GATE6_SCHEME.md](docs/GATE6_SCHEME.md), [docs/GATE_REPORT_GATE5.md](docs/GATE_REPORT_GATE5.md), and [docs/GATE_REPORT_GATE6.md](docs/GATE_REPORT_GATE6.md).

---

## 60-second quickstart

Requirements: Python 3.11+ (tested 3.15), git. No third-party packages are needed for the core or tests. `pyarrow` is optional and only needed to compile the FlyWire Parquet.

```bash
git clone https://github.com/BountyHunterCrypto/fluidfly.git
cd fluidfly

# 1. Run every local gate: purity, unit tests, Gate 1/3/4/5 demos, baselines, params docs, size.
python scripts/ff.py test
#    or: python tools/ci.py && python scripts/size.py

# 1a. Build the offline executable zipapp and run it (no network, stdlib only).
python scripts/ff.py binary
python dist/fluidfly.pyz version
python dist/fluidfly.pyz demo --ticks 5

# 1a1. Native standalone executable (needs optional PyInstaller: pip install pyinstaller).
python scripts/ff.py native
python scripts/smoke_native.py

# 1a2. Coverage floor check (needs optional dev tool coverage.py: pip install coverage).
python scripts/ff.py coverage
#      or: python -m pip install coverage && python tools/coverage_check.py

# 1a3. Native tracer kernel (needs optional ziglang/gcc/clang) + throughput floor.
python scripts/ff.py native-kernel
python scripts/ff.py bench

# 1b. Gate 4 replay + snapshot demo.
python scripts/ff.py gate4

# 1c. Gate 5 ports + adapters demo (headless, TUI, web, creature sim, notebook).
python scripts/ff.py gate5

# 1d. Gate 6 plugin proof (E1-E11 economy, genetics, evolution, exploration).
python scripts/ff.py gate6

# 2. Deterministic rest-grid twin run (seed 42, 1000 ticks, byte-identical logs/state).
python scripts/ff.py demo

# 2b. Gate 3: 60 s closed loop and four-controller baselines / parity.
python scripts/ff.py gate3
#    or: python tools/gate3_demo.py && python tools/gate3_baselines.py

# 3. Pull the verified core data bundle into ./bundle (gitignored, ~1.77 GB with repos).
python scripts/ff.py bundle --profile core

# 4. Compile a deterministic 20k-neuron FlyWire CSR shard (~2.8 MB, 37.4x smaller).
python scripts/ff.py compile --subset 20000
```

On macOS/Linux you can use `make test`, `make demo`, `make bundle`, `make compile`, `make size`, `make clean-local`.

### Pull the core bundle on any OS

```powershell
# Windows PowerShell
powershell -ExecutionPolicy Bypass -File scripts\pull_core_bundle.ps1 --profile core
```

```sh
# macOS / Linux
sh scripts/pull_core_bundle.sh --profile core
```

```bash
# Directly, everywhere Python 3.11+ exists
python scripts/pull_core_bundle.py --profile core
```

Profiles: `minimal` (Eon brain table + neuron list, ~104 MB), `core` (adds canonical FlyWire connections, root IDs, annotations, Eon + Shiu repos), `full` (adds verified MaleCNS v1.0 weights/annotations/neurotransmitters, BANC v888 meta/edgelist, FlyWire v783 harmonized synapse Parquet, and FlyWire v783 skeleton table), `repos` (repos only). Every file is SHA-256 verified against `data/manifest.yaml`; partial downloads resume; logs go to `logs/bundle-pull-*.log`.

---

## What is in the box

| Layer | Path | Contract |
|---|---|---|
| Core | `core/` | Pure deterministic simulation. Allowed imports are listed in `core/manifest.json`: stdlib + `math` (libm) only. No renderer, HTTP, terminal, plugins, ambient clock, or OS entropy. |
| Params | `params/fluidfly-1.0.json` | Versioned schema v3. Every simulation constant lives here. Strict validation + forward migration. |
| Ports | `ports/` | Renderer, input, clock, content-pack, storage, and metric-sink protocols; two or more in-repo implementations each; conformance kit. |
| Adapters | `adapters/` | Headless, TUI, web dashboard, creature sim, and notebook adapters; launched from config with no rebuild. |
| Tools | `tools/` | Developer/CI entry points outside core: AST purity gate, local CI, Gate 1/3/4/5 demos, four-controller baselines, eon-bridge server. |
| Tests | `tests/` | Standard-library `unittest` suite (199 tests): RNG, config/migration, event log, purity, field invariants, Q-criterion, pressure, degradation, tracers, brain, coupling, replay, snapshots, metrics, ports, adapters, creature sim, economy/evolution, binary, coverage helpers, and data-plane tests. |
| Data plane | `data/` | `manifest.yaml` single source of truth; `fetch.py` verified resume; `compile.py` deterministic CSR. |
| Bundle puller | `scripts/pull_core_bundle.py` (+ `.ps1`, `.sh`) | Cross-platform, stdlib-only, verified, resumable. |
| Notebooks | `notebooks/` | `00_compile.ipynb` streams/compiles/prunes in Colab; `10_baseline.ipynb` runs the gate. |
| CI | `.github/workflows/` | `ci.yml` matrix; `pr.yml` gate; `nightly.yml` real-data job; `verify.yml` weekly hash drift check; `docs.yml` docs/docstring/size checks; `release.yml` tagged zipapp + native executable builds. |
| Plugins | `plugins/` | Optional economy/genetics/evolution/worldgen live outside core; the creature-sim adapter implements them without core imports; core boots with the directory absent. |

The one rule, enforced by `tools/check_core_purity.py` (AST scan + `core/manifest.json`) and CI:

```
adapters/*  ->  ports/  ->  core/
```

Core never imports adapters, ports, plugins, display, network, wall-clock, or randomness libraries. Gate 5 ports and all five adapters are implemented and conformance-tested.

---

## Gate status

### Gate 1 — skeleton, config, RNG, determinism

- Pure core package with module contracts in `core/*/README.md`.
- Versioned config schema v3 (`params/fluidfly-1.0.json`), strict typed errors, v0/v1/v2 -> v3 migration.
- Partitioned RNG streams (PCG64) derived from the master seed; `math`-based deterministic Gaussian.
- Canonical event log (`fluidfly-eventlog-v1`) with SHA-256.
- Empty-grid twin runs produce byte-identical event logs and state hashes.
- Purity gate and local CI.

### Gate 2 — field layer

- **D3Q19 LBM with BGK collision** and periodic streaming: `f_i(x+c_i,t+1) = f_i - (f_i - f_i^eq)/tau + F_i` (optional Guo forcing).
- **Viscosity:** `nu_lat = cs^2 (tau - 0.5)` with `cs^2 = 1/3`; physical conversion `nu_m2_s = nu_lat dx^2 / dt`.
- **Hard invariants per tick:** CFL (`max|u_lat| <= 1`), diffusion number (`D dt / dx^2 <= 1/6`), relative mass drift. Violations raise typed errors (`CFLViolation`, `DiffusionNumberViolation`, `MassDriftViolation`, `TauViolation`); never warnings.
- **Diagnostics:** vorticity, Q-criterion `Q = 0.5(||Omega||^2 - ||S||^2)` in physical s^-2, local-maximum Q cores above threshold published as `rendezvous` events on the bus.
- **Pressure:** 3D periodic Jacobi pressure sweeps solving `laplacian(p) = -rho div((u.grad)u)` with residual reported per tick.
- **Degradation:** bounded viscosity ramp (`set_tau` / `ramp_tau`); clamps are logged, never silent. With zero forcing the flow coasts to dispersal while mass stays conserved.
- **Forcing:** Guo forcing conserves mass and changes the flow.
- **Gate 1 demo:** seed 42, 1000 ticks, 1101 events, 162,471 event bytes; current schema-v3 event-log SHA-256 `20039a370bbf3601123aea3c5c13c85088f49ba9451d625fbc0c97c997c1c7ec`; twin run byte-identical; ~219 ticks/sec on the development workstation (pure Python, debug/interpreted). (Schema v2 historical hash: `22f56e42...`.)

### Gate 3 - agents, brain, coupling, scalar

- **Agents:** `core/agents/tracers.py` advects Lagrangian tracers with `u*dt + sqrt(2Ddt)N(0,1)` from the partitioned `agents` PCG64 stream; periodic domain; centroid/spread diagnostics.
- **Brain:** `core/brain/` ships `CSRGraph` (fan-in normalization, degree-matched shuffle, uniform random, surrogate generator, compiled-artifact loader), deterministic conductance/current LIF, `NeuralSubstrate` with four conforming backends (`surrogate`, `shiu`, `full-cns` with 15 ms decimation, `eon-bridge` clean-room bridge), `SparseKC` novelty, `CentralComplex` heading, `TDAgent` TD(lambda) with eligibility traces, `DescendingReadout`, optional **non-biological** plasticity (off by default), and a 240 Hz `BrainClock` decoupled from the sim tick.
- **Coupling / scalar:** swappable `linear` / `saturating` bridges (`coupling.bridge`), body-force assembly `f = alpha*a_desc - beta*grad(p) + gamma*(omega x u)` with counted/logged clamps, and `ScalarField` conservative advection-diffusion with delivery-triggered reward into TD.
- **Closed loop:** `core/sim/engine.py` runs tracers + brain + coupling + scalar when enabled in schema v3 config; all Gate 3 features default **disabled**, so Gate 1/2 logs/behavior are unchanged.
- **Baselines:** connectome, degree-matched shuffled wiring, uniform random graph, and equal-parameter MLP; every table reports all four columns and marks `LOSS` when the connectome does not win. `pr.yml` runs `tools/gate3_baselines.py` as a separate CI job.
- **Gate 3 demo:** 60 s closed loop (1200 ticks, 14,400 brain steps, CFL 0.457, mass drift 2.1e-11); parity eon-bridge vs shiu correlation 0.9906; fan-in A/B raw saturates and normalized wins the localized-response task.

### Gate 4 - input tape/replay, snapshots, metric sinks

- **Input tape:** `core/record/tape.py` canonical JSONL tape; `Engine(config, record_inputs=True)` records `set_tau`, `ramp_tau`, `inject_force`, `deposit_scalar`; `Engine(config, tape=...)` replays byte-identical event logs and state hashes.
- **Snapshots:** `core/record/snapshot.py` content-addressed `<sha256>.json`, format v2 with `state_hash`; v0/v1 migration with recorded diff; reload verifies hash and exact 10-tick continuation; tamper/future version rejected.
- **Metric sinks:** `BoundedMetricQueue` + `MetricRecorder` (non-blocking, drops counted, sink never called from a tick); `ports/metric_sinks.py` null/memory/stdout/CSV/JSONL/optional Parquet.
- **Gate 4 demo:** 3 tape entries, replay identical, reload hash match, continuation match; `tools/gate4_demo.py`.

### Gate 5 - ports and adapters

- **Ports:** `ports/` ships protocols + two or more implementations for Renderer (`NullRenderer`, `TextRenderer`, `CanvasRenderer`), Input (`NullInput`, `ScriptedInput`, `TapeInput`), Clock (`FixedClock`, `SteppingClock`), ContentPack (`StaticContentPack`, `MemoryContentPack`), Storage (`MemoryStorage`, `FileStorage`), and MetricSink (null/memory/stdout/CSV/JSONL/optional Parquet).
- **Conformance kit:** `ports/conformance.py` `check_*` functions; `tests/test_ports.py` runs them against every in-repo port and `MarkdownRenderer`.
- **Headless adapter:** `adapters/headless` loads config, optionally replays a tape, writes event log + optional snapshot, prints metrics, exits by status code.
- **TUI adapter:** `adapters/tui` renders an ASCII density heatmap + metrics/log pane via `TextRenderer`; optional ANSI animation.
- **Web dashboard:** `adapters/web` stdlib HTTP server + HTML/JS canvas: Re, nu, rendezvous rate, latency histogram, reward signal, live event log, field view, replay scrubber, `/api/step`.
- **Creature sim:** `adapters/game` 40-gene genomes, bodies, metabolism, six-item market, terrain exploration, player-driven expression drift with plasticity cost proportional to delta. Built entirely in the adapter; core untouched.
- **Notebook adapter:** `adapters/notebook` Markdown renderer; fifth-adapter worked example for `docs/ADAPTERS.md`.
- **Launcher:** `python -m adapters <headless|tui|web|game|notebook> ...`; all launch from config with no rebuild.
- **Gate 5 demo:** ports conformance + all five adapters; `tools/gate5_demo.py`.

### Gate 6 - plugins, full CNS data, and native acceleration (external sign-offs remain)

- **Optional plugins (`plugins/`, never imported by core):** `genetics.py` (40 genes with explicit ranges, mutation kernel, many-to-many pleiotropy, `plasticity_cost = coeff * sum(|delta|)`), `items.py` (40 force-term items with `fluidfly-item-v1` wire format and `additive`/`max`/`replace` overlap rules; pickup edits one gene, no inventory), `economy.py` (named faucets/sinks, anti-idle-farm diminishing returns, market), `power.py` (five tracks each with a named hard counter), `reproduction.py` (soft carrying capacity with a positive floor, bounded refugia, explicit extinction/reseed), `exploration.py` (visit-count novelty with no hardcoded waypoints). Covers E1-E11; `tests/test_plugins.py` (14 tests) and `tools/gate6_plugins_demo.py`.
- **Full CNS manifest (`full` profile):** verified SHA-256, license, size, and per-entry `retrieved` date for MaleCNS v1.0 weights/annotations/neurotransmitters (1.05 GB, 14.5 MB, 43.3 MB), BANC v888 meta + v3 edgelist (57.6 MB, 359 MB), FlyWire v783 harmonized synapse Parquet (`fafb_783_synapses.parquet`, 2.04 GB), and FlyWire v783 skeleton table (`sk_lod1_783_healed_ds2.parquet`, 5.36 GB). All are CC BY 4.0 and streamed only (never committed). The canonical raw Zenodo synapse Feather (`flywire_synapses_783.feather`, 9.49 GB), MaleCNS `syn-points` (13.06 GB), and BANC v888 `synapses_v3_enriched.parquet` (19.73 GB) remain unlisted.
- **`brain.full_cns_artifact` config:** optional string (default `""`); when `brain.backend == "full-cns"`, `Engine` loads a compiled CSR artifact directory (shard 0) via `load_compiled_artifact`; missing path raises `FileNotFoundError`; non-`full-cns` backends with a path raise `ConfigError`. See `docs/GATE6_SCHEME.md`.
- **Gate 6 hardening also includes:** offline zipapp (`dist/fluidfly.pyz`), native PyInstaller executable (`scripts/build_native.py`), bit-identical native tracer kernel meeting the Q4 1e6/s floor (`native/fast_tracers.c`, `plugins/native_tracers.py`, `scripts/build_fast_tracers.py`), coverage floor gate (`tools/coverage_check.py`), `--commercial` license filter, CC BY attribution headers in compiled artifacts, and the tracer throughput benchmark.

### Test result (this checkout)

```text
python tools/check_core_purity.py   -> core purity: OK (32 files scanned, zero forbidden imports)
python -m unittest discover -s tests -> Ran 199 tests ... OK
python tools/gate1_demo.py          -> GATE 1 OK: determinism proof passed
python tools/gate3_demo.py          -> GATE 3 OK: closed loop stable for 60 s
python tools/gate3_baselines.py     -> R-track baselines: OK
python tools/gate4_demo.py          -> GATE 4 OK: tape replay and snapshots verified
python tools/gate5_demo.py          -> GATE 5 OK: all adapters launched from config; ports conform
python tools/gate6_plugins_demo.py  -> GATE 6 PLUGINS OK (E1-E11)
python tools/coverage_check.py      -> core 91.97% / overall 88.47% (floors 80/60)
python tools/bench_tracers.py       -> Q4 floor PASS with native kernel (13-17.5M/s; pure Python ~122k/s)
python scripts/gen_params_doc.py --check -> PARAMETERS.md is up to date
python scripts/size.py              -> SIZE PASS: all ceilings green
```

`docs/GATE_REPORT.md` has the Gate 2 report; `docs/GATE_REPORT_GATE3.md` and `docs/GATE_REPORT_GATE4.md` have Gates 3-4; `docs/GATE_REPORT_GATE5.md` has Gate 5; `docs/GATE_REPORT_GATE6.md` has Gate 6; `docs/WORKLOG.md` has the chronological work log; `docs/PARAMETERS.md` is generated from the JSON parameter file.

---

## Core bundle (pulled here)

`bundle/` is generated and gitignored. Current `core` profile contents:

| Artifact | Bytes | Source | License |
|---|---:|---|---|
| `flywire/2025_Connectivity_783.parquet` | 100,804,642 | Eon `fly-brain` (identical to Shiu v783 table) | CC BY 4.0 data / GPL-2.0 code |
| `flywire/2025_Completeness_783.csv` | 3,465,987 | Eon `fly-brain` | CC BY 4.0 |
| `flywire/Completeness_783.csv` | 3,327,347 | Shiu et al. | MIT |
| `flywire/proofread_connections_783.feather` | 852,022,274 | Zenodo 10676866 | CC BY 4.0 |
| `flywire/proofread_root_ids_783.npy` | 1,114,168 | Zenodo 10676866 | CC BY 4.0 |
| `flywire/Supplemental_file1_neuron_annotations.tsv` | 31,720,298 | `flyconnectome/flywire_annotations` | CC BY 4.0 |
| `repos/eon-fly-brain/` | git clone | `eonsystemspbc/fly-brain` @ `72b04ce` | GPL-2.0-or-later |
| `repos/shiu-drosophila-brain-model/` | git clone | `philshiu/Drosophila_brain_model` @ `91bdd1e` | MIT |

Total core bundle: **1,765,616,707 bytes (1.77 GB)** including repo git metadata; raw file payload is **992,454,716 bytes (992.5 MB)**. `bundle/BUNDLE_MANIFEST.json` records every file, hash, repo commit, and the manifest hash. `bundle/` is scratch: `python scripts/clean_local.py` removes it; `--keep-bundle` preserves it.

MaleCNS v1.0, BANC v888, the FlyWire v783 harmonized synapse Parquet, and the FlyWire v783 skeleton table are in the `full` profile with verified SHA-256 hashes, licenses, and retrieval dates and are never committed; they are **not** in the `minimal`/`core` profiles. The canonical raw Zenodo synapse Feather (9.49 GB) and the per-synapse point tables remain unlisted. Pull `full` only on scratch/cloud disk. See [DATA.md](DATA.md) and [docs/GATE6_SCHEME.md](docs/GATE6_SCHEME.md).

---

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — layer diagram, module contracts, determinism rules, gate plan.
- [DATA.md](DATA.md) — data tiers, manifest schema, storage law, bundle profiles.
- [COSTS.md](COSTS.md) — free-tier limits for Colab, Kaggle, Drive, Actions, LFS.
- [PROVENANCE.md](PROVENANCE.md) — per-file source URL, license, retrieval date, SHA-256, handling.
- [BENCH.md](BENCH.md) — benchmark log.
- [CONTRIBUTING.md](CONTRIBUTING.md) — DCO, local checks, PR rules.
- [SECURITY.md](SECURITY.md) — disclosure placeholder.
- [CHANGELOG.md](CHANGELOG.md) — release history.
- [docs/COMPLETE_GUIDE.md](docs/COMPLETE_GUIDE.md) - single end-to-end manual: every file/module, architecture, install, usage, config, outputs, troubleshooting.
- [docs/RESEARCH_NOTES.md](docs/RESEARCH_NOTES.md) - comparable projects (Palabos, waLBerla, FluidX3D, Lettuce, Shiu, Eon, FlyScore, FlyBench, Creatures, Black & White) and adopted decisions.
- [docs/GATE6_SCHEME.md](docs/GATE6_SCHEME.md) - Gate 6 items 1-2: optional plugins (E1-E11), full CNS manifest entries, `brain.full_cns_artifact`.
- [docs/GATE5_SCHEME.md](docs/GATE5_SCHEME.md) - detailed Gate 5 scheme: ports, adapters, dashboard, creature sim, launch.
- [docs/ADAPTERS.md](docs/ADAPTERS.md) - how to add a sixth adapter without reading core source.
- [docs/GATE3_SCHEME.md](docs/GATE3_SCHEME.md) - detailed Gate 3 scheme: data flow, modules, equations, config, baselines, determinism.
- [docs/AI_HANDOFF.md](docs/AI_HANDOFF.md) - copy-paste reference for other AIs continuing or integrating FLUIDFLY.
- [docs/GATE_REPORT_GATE5.md](docs/GATE_REPORT_GATE5.md) - Gate 5 report.
- [docs/GATE_REPORT_GATE3.md](docs/GATE_REPORT_GATE3.md) - Gate 3 report.
- [docs/GATE_REPORT.md](docs/GATE_REPORT.md) - Gate 2 report.
- [docs/WORKLOG.md](docs/WORKLOG.md) - chronological work log.
- [docs/PARAMETERS.md](docs/PARAMETERS.md) - generated parameter reference.
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) - generated public API reference (modules, classes, signatures, docstrings).
- [docs/FULL_PROFILE_RUN.md](docs/FULL_PROFILE_RUN.md) - verified `full`-profile fetch log and real MaleCNS/BANC compile measurements.
- [docs/SIGN_OFFS.md](docs/SIGN_OFFS.md) - pending external sign-offs (A7, S11, Z2) with exact steps and evidence to record.
- [GATES.md](GATES.md) - acceptance gates (G0, L, P, B, R, X, D, S, A, E, Q, Z).
- [GATE_STATUS.md](GATE_STATUS.md) - honest pass/partial/todo status against GATES.md.
- [DETERMINISM.md](DETERMINISM.md) - every nondeterminism source and its pin.

## Platforms and binary

- **Windows / Linux / macOS source:** pure Python 3.11+; CI matrix runs Ubuntu, Windows, and macOS on Python 3.11-3.13.
- **Offline zipapp:** `python scripts/ff.py binary` (or `make binary`) builds `dist/fluidfly.pyz` with stdlib only; requires a Python interpreter.
- **Native standalone executable:** `python scripts/ff.py native` (or `make native`) uses optional PyInstaller (`pip install pyinstaller`) to build `dist/native/fluidfly(.exe)`; verified locally on Windows (~161 MB onefile latest build, 161,538,029 bytes, sha256 `4c4f83c6...ab92c3405`; earlier builds 161,357,983, 161,356,244, 161,355,548, and 159,203,072 bytes; runs `version` 0.6.3 and `demo`) and built/smoke-tested on Ubuntu/Windows/macOS in CI. PyInstaller does not cross-compile; build on the target OS.
- **Native tracer kernel (Q4):** `python scripts/ff.py native-kernel` compiles `native/fast_tracers.c` with optional ziglang/gcc/clang into `native/fast_tracers.{dll,so,dylib}`; `plugins/native_tracers.py` loads it via ctypes. It is bit-identical to the pure-Python reference and measured **13-17.5M tracer-steps/sec** on repeated single-core runs (initial run 5.77M/s under load; pure Python fallback ~122,000/s). `python scripts/ff.py bench` exits 0 on the floor. Build outputs are gitignored; the source is tracked.
- **Packaged installers:** no native MSI/PKG/DEB installers are shipped yet; macOS/Linux packaged installers are **experimental** and must be built by downstream packagers. Use `git clone` + `python -m adapters ...`, the zipapp, or the PyInstaller executable. Tagged release `v0.6.3` publishes the zipapp and Linux/Windows/macOS native executables as GitHub release assets (built and smoke-tested by `release.yml`).

## Data attribution

FlyWire v783 connectome, annotation, synapse, and skeleton data are by the
FlyWire Consortium and are used under **CC BY 4.0** (Dorkenwald et al.,
*Nature* 634:124-138, 2024; Schlegel et al., *Nature* 634:139-152, 2024;
Eckstein et al., *Cell* 187:2574-2594, 2024). FlyWire v783 harmonized synapse
Parquet (`fafb_783_synapses.parquet`, Lee Lab `compiled_data/fafb_783/`) and
the skeleton table (Zenodo 10877326 `sk_lod1_783_healed_ds2.parquet`) are
verified in the `full` profile under CC BY 4.0. MaleCNS v1.0 is by the FlyEM
project at HHMI Janelia with the University of Cambridge, MRC LMB, and Google
Research, used under **CC BY 4.0** (Berg et al., *Cell* 189(18):5504-5526,
2026, doi:10.1016/j.cell.2026.08.015). BANC v888 is by Bates et al., *Nature*
(2026), doi:10.1038/s41586-026-10735-w, used under **CC BY 4.0** via Harvard
Dataverse doi:10.7910/DVN/7WTH1N and the Lee Lab GCS bucket. Shiu et al.
`Drosophila_brain_model` code is MIT; Eon Systems `fly-brain` is
GPL-2.0-or-later and is never linked into core. Raw data is not redistributed
here; compiled artifacts carry this attribution header. See [NOTICE](NOTICE),
[PROVENANCE.md](PROVENANCE.md), and [DATA.md](DATA.md).

## What this is not

- **Not a mind upload.** Nothing here reads, scans, or transfers a brain; the
  project is a simulation engine with a connectome-constrained controller.
- **Not a validated emulation** of a real fly or any other animal. The brain
  layer (Gate 3) is a reduced model constrained by the FlyWire v783 connectome
  and is evaluated against explicit baselines, not claimed as biological truth.
- **Connectome-constrained, not connectome-defined.** Wiring statistics are one
  input; the surrogate backend exists so the build never blocks on data.
- **Not a network tool or botnet.** Core is offline by construction: no socket,
  HTTP, telemetry, or phone-home imports are allowed, and CI enforces it.

## License

Engine code: Apache-2.0 (SPDX headers in every source file). Specifications and docs: CC0-1.0 where noted. Data keeps its upstream license. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
