# FLUIDFLY

**A deterministic, headless simulation engine where a transport fabric is governed by incompressible Navier–Stokes, agents are Lagrangian tracers steered by a real insect connectome, and commands travel as advected scalars rather than addressed packets.**

The engine knows nothing about how it is displayed. Every consumer arrives through an adapter.

> **Current status: Gates 1-5 complete; Gate 6 hardening in progress.** The pure-Python core builds a deterministic D3Q19 BGK lattice-Boltzmann field with hard invariants, Jacobi pressure sweeps, Q-criterion rendezvous events, and a bounded viscosity-degradation ramp. Gate 3 adds tracers, a connectome-constrained LIF brain with four backends, coupling, scalar commands, and four baselines. Gate 4 adds input-tape replay, content-addressed snapshots, and bounded metric sinks. Gate 5 adds ports with conformance tests and five config-launched adapters: headless, TUI, web dashboard, creature sim, and notebook. Gate 6 hardening adds the economy/evolution contracts (E3-E11), offline zipapp executable, stdlib/coverage.py coverage gate, `--commercial` license filter, CC BY attribution headers, and the tracer throughput benchmark. Remaining blockers are explicit in [GATE_STATUS.md](GATE_STATUS.md): native standalone binary, 1e6 tracer-steps/sec floor (pure Python measured 134,584/s), and external sign-offs. See [docs/GATE_REPORT_GATE5.md](docs/GATE_REPORT_GATE5.md) and [docs/GATE_REPORT_GATE6.md](docs/GATE_REPORT_GATE6.md).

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

# 1a2. Coverage floor check (needs optional dev tool coverage.py: pip install coverage).
python scripts/ff.py coverage
#      or: python -m pip install coverage && python tools/coverage_check.py

# 1a3. Tracer throughput benchmark (records Q4 gap honestly; exits 1 below 1e6/s).
python scripts/ff.py bench

# 1b. Gate 4 replay + snapshot demo.
python scripts/ff.py gate4

# 1c. Gate 5 ports + adapters demo (headless, TUI, web, creature sim, notebook).
python scripts/ff.py gate5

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
# Directly, everywhere Python 3.9+ exists
python scripts/pull_core_bundle.py --profile core
```

Profiles: `minimal` (Eon brain table + neuron list, ~104 MB), `core` (adds canonical FlyWire connections, root IDs, annotations, Eon + Shiu repos), `full` (core + body/vision/control repos), `repos` (repos only). Every file is SHA-256 verified against `data/manifest.yaml`; partial downloads resume; logs go to `logs/bundle-pull-*.log`.

---

## What is in the box

| Layer | Path | Contract |
|---|---|---|
| Core | `core/` | Pure deterministic simulation. Allowed imports are listed in `core/manifest.json`: stdlib + `math` (libm) only. No renderer, HTTP, terminal, plugins, ambient clock, or OS entropy. |
| Params | `params/fluidfly-1.0.json` | Versioned schema v3. Every simulation constant lives here. Strict validation + forward migration. |
| Ports | `ports/` | Renderer, input, clock, content-pack, storage, and metric-sink protocols; two or more in-repo implementations each; conformance kit. |
| Adapters | `adapters/` | Headless, TUI, web dashboard, creature sim, and notebook adapters; launched from config with no rebuild. |
| Tools | `tools/` | Developer/CI entry points outside core: AST purity gate, local CI, Gate 1/3/4/5 demos, four-controller baselines, eon-bridge server. |
| Tests | `tests/` | Standard-library `unittest` suite (183 tests): RNG, config/migration, event log, purity, field invariants, Q-criterion, pressure, degradation, tracers, brain, coupling, replay, snapshots, metrics, ports, adapters, creature sim, economy/evolution, binary, coverage helpers, and data-plane tests. |
| Data plane | `data/` | `manifest.yaml` single source of truth; `fetch.py` verified resume; `compile.py` deterministic CSR. |
| Bundle puller | `scripts/pull_core_bundle.py` (+ `.ps1`, `.sh`) | Cross-platform, stdlib-only, verified, resumable. |
| Notebooks | `notebooks/` | `00_compile.ipynb` streams/compiles/prunes in Colab; `10_baseline.ipynb` runs the gate. |
| CI | `.github/workflows/` | `ci.yml` matrix; `pr.yml` gate; `nightly.yml` real-data job; `verify.yml` weekly hash drift check. |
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
- **Gate 1 demo:** seed 42, 1000 ticks, 1101 events, 162,231 event bytes; current schema-v3 event-log SHA-256 `250a6458a2e34f87ebfc8228dd682837aeb3cb711e4bccebcf2b297a8c896844`; twin run byte-identical; ~219 ticks/sec on the development workstation (pure Python, debug/interpreted). (Schema v2 historical hash: `22f56e42...`.)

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

### Test result (this checkout)

```text
python tools/check_core_purity.py   -> core purity: OK (31 files scanned, zero forbidden imports)
python -m unittest discover -s tests -> Ran 159 tests ... OK
python tools/gate1_demo.py          -> GATE 1 OK: determinism proof passed
python tools/gate3_demo.py          -> GATE 3 OK: closed loop stable for 60 s
python tools/gate3_baselines.py     -> R-track baselines: OK
python tools/gate4_demo.py          -> GATE 4 OK: tape replay and snapshots verified
python tools/gate5_demo.py          -> GATE 5 OK: all adapters launched from config; ports conform
python scripts/gen_params_doc.py --check -> PARAMETERS.md is up to date
python scripts/size.py              -> SIZE PASS: all ceilings green
```

`docs/GATE_REPORT.md` has the Gate 2 report; `docs/GATE_REPORT_GATE3.md` and `docs/GATE_REPORT_GATE4.md` have Gates 3-4; `docs/GATE_REPORT_GATE5.md` has Gate 5; `docs/WORKLOG.md` has the chronological work log; `docs/PARAMETERS.md` is generated from the JSON parameter file.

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

The full FlyWire synapse table (9.5 GB), skeletons (5.4 GB), MaleCNS v1.0, and BANC v888 are **not** in the Gate 2 core profile. They are planned Gate 6 sources and are never committed. See [DATA.md](DATA.md).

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
- [docs/GATE5_SCHEME.md](docs/GATE5_SCHEME.md) - detailed Gate 5 scheme: ports, adapters, dashboard, creature sim, launch.
- [docs/ADAPTERS.md](docs/ADAPTERS.md) - how to add a sixth adapter without reading core source.
- [docs/GATE3_SCHEME.md](docs/GATE3_SCHEME.md) - detailed Gate 3 scheme: data flow, modules, equations, config, baselines, determinism.
- [docs/AI_HANDOFF.md](docs/AI_HANDOFF.md) - copy-paste reference for other AIs continuing or integrating FLUIDFLY.
- [docs/GATE_REPORT_GATE5.md](docs/GATE_REPORT_GATE5.md) - Gate 5 report.
- [docs/GATE_REPORT_GATE3.md](docs/GATE_REPORT_GATE3.md) - Gate 3 report.
- [docs/GATE_REPORT.md](docs/GATE_REPORT.md) - Gate 2 report.
- [docs/WORKLOG.md](docs/WORKLOG.md) - chronological work log.
- [docs/PARAMETERS.md](docs/PARAMETERS.md) - generated parameter reference.
- [GATES.md](GATES.md) - acceptance gates (G0, L, P, B, R, X, D, S, A, E, Q, Z).
- [GATE_STATUS.md](GATE_STATUS.md) - honest pass/partial/todo status against GATES.md.
- [DETERMINISM.md](DETERMINISM.md) - every nondeterminism source and its pin.

## Platforms and binary

- **Windows / Linux / macOS source:** pure Python 3.11+; CI matrix runs Ubuntu, Windows, and macOS on Python 3.11-3.13.
- **Executable:** `python scripts/ff.py binary` (or `make binary`) builds `dist/fluidfly.pyz`, a single-file offline zipapp. It requires a Python interpreter; it is **not** a native standalone binary.
- **Packaged installers:** no native MSI/PKG/DEB installers are shipped yet; macOS/Linux packaged installers are **experimental** and must be built by downstream packagers. Use `git clone` + `python -m adapters ...` or the zipapp.
- **Known blocker:** the 1e6 tracer-steps/sec single-core floor is not reachable in pure Python (measured 134,584/s). See `BENCH.md` and `GATE_STATUS.md`.

## Data attribution

FlyWire v783 connectome and annotation data are by the FlyWire Consortium and
are used under **CC BY 4.0** (Dorkenwald et al., *Nature* 634:124-138, 2024;
Schlegel et al., *Nature* 634:139-152, 2024; Eckstein et al., *Cell*
187:2574-2594, 2024). Shiu et al. `Drosophila_brain_model` code is MIT; Eon
Systems `fly-brain` is GPL-2.0-or-later and is never linked into core. Raw data
is not redistributed here; compiled artifacts carry this attribution header.
See [NOTICE](NOTICE), [PROVENANCE.md](PROVENANCE.md), and [DATA.md](DATA.md).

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
