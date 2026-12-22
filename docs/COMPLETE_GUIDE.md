<!-- SPDX-License-Identifier: CC0-1.0 -->
# FLUIDFLY — Complete Guide (what everything does, how to install, use, and extend it)

This is the single end-to-end manual for FLUIDFLY: the map of every directory and
file, how the pieces connect, how to install/run everything on Windows, Linux,
or macOS, how to read the outputs, and what is known not to work yet.

**What FLUIDFLY is:** a deterministic, headless simulation engine. A 3D
lattice-Boltzmann fluid moves tracer agents; a connectome-constrained
leaky-integrate-and-fire brain with four backends reads local sensors and pushes
the fluid through parameterized bridges; commands are advected scalar fields;
every run can be recorded, replayed, snapshotted, and observed through five
front-ends.

**What FLUIDFLY is not:** not a mind upload, not a validated biological
emulation, not a network tool, not a game engine. It is a connectome-constrained
simulation framework with optional economy/evolution plugins and a creature-sim
adapter.

---

## 1. Architecture in one picture

```
                      params/fluidfly-1.0.json (schema v3)
                                   |
                                   v
  adapters/*  ------>  ports/  ------>  core/
  (headless, TUI,       (contracts +     (math, config, field, agents, brain,
   web, creature sim,    conformance)     coupling, scalar, sim, record)
   notebook)                                  ^
                                              |
  plugins/* (optional: genetics, items, economy, power, reproduction,
             exploration, native_tracers) ---+
```

Strict dependency direction: `adapters -> ports -> core`. Core imports only the
stdlib allow-list in `core/manifest.json` plus `math` (libm) and other `core.*`
modules. `tools/check_core_purity.py` AST-scans every `core/**/*.py` and fails CI
on any violation. Core never imports ports, adapters, plugins, network, display,
wall-clock, `random`, `subprocess`, or third-party packages.

### One tick in the engine (`core/sim/engine.py`)

1. `tick += 1`; collect queued/tape external inputs (`input` events; `set_tau`,
   `ramp_tau`, `inject_force`, `deposit_scalar`).
2. `LBMField.step(force=...)`: D3Q19 BGK collision + periodic streaming, using
   the force assembled on the previous tick (if closed loop enabled).
3. Hard invariants (when `invariants.enabled`): diffusion number `<= 1/6`,
   CFL `<= 1`, relative mass drift `<= tolerance`. Violations raise typed errors
   (`CFLViolation`, `DiffusionNumberViolation`, `MassDriftViolation`).
4. Q-criterion cores above `physics.q_threshold_s2` -> `rendezvous` events.
5. `field_tick` diagnostics event (pressure residual, speed, CFL, mass drift,
   Q max, core count).
6. Optional closed loop (disabled by default):
   - `TracerSystem.step`: advect/diffuse tracers from the `agents` stream.
   - `ScalarField`: deposit/advect/diffuse; sink crossing -> `delivery` event,
     reward `1.0` -> `BrainController.reinforce` -> TD(lambda) update.
   - `BrainClock.advance(dt)`: 240 Hz brain steps (independent of tick size).
   - `BrainController.step`: sensory features -> bridge -> KC novelty -> LIF
     substrate -> descending readout -> heading/TD.
   - `ForceAssembler.assemble`: `f = alpha*force_scale*a_desc - beta*grad(p) +
     gamma*(omega x u)`, clamps counted and logged as `force_clamped`.
   - `closed_loop` sample event every `sample_every` ticks.
7. `sample` event every `sample_every` ticks (deterministic `sim` RNG draw).

### Closed-loop data flow

```
field u, rho, p, vorticity
        |  sensors: [mean ux,uy,uz, centroid x/y, spread]
        v
Bridge.sensors_to_features -> BrainController
   SparseKC novelty -> substrate (surrogate/shiu/full-cns/eon-bridge)
   -> descending readout (3-vector) -> CentralComplex heading
   -> TDAgent value/reward
        |  actuator
        v
Bridge.readout_to_force -> ForceAssembler -> pending force (next tick LBM)
        ^
        | delivery reward 1.0
ScalarField source -> advection/diffusion -> sink threshold -> delivery event
        ^
TracerSystem <--- field velocity (u_phys = u_lat*dx/dt)
```

---

## 2. Complete file and directory map

### Top level

| Path | What it is / does |
|---|---|
| `README.md` | Project overview, quickstart, gate status, platform/binary notes |
| `ARCHITECTURE.md` | Layer diagram, module contracts, determinism rules, gate plan |
| `GATES.md` | Acceptance gate list (G0, L, P, B, R, X, D, S, A, E, Q, Z) |
| `GATE_STATUS.md` | Honest per-gate PASS/PARTIAL/blocked status with evidence |
| `DETERMINISM.md` | Every nondeterminism source and its pin (RNG streams, float rules, ordering, clock) |
| `BENCH.md` | Measured benchmarks (Gate 1/3/4/5/6, Q4 native/Python rates) |
| `CHANGELOG.md` | Version history 0.1.0 -> 0.6.3 |
| `LICENSE` | Apache-2.0 full text |
| `NOTICE` | Third-party attribution (FlyWire, Shiu, Eon, FlyGym, etc.) |
| `PROVENANCE.md` | Per-file source URLs, licenses, SHA-256, retrieval dates, handling |
| `CONTRIBUTING.md` | DCO sign-off, local checks, adapter/data contribution rules |
| `SECURITY.md` | Private vulnerability reporting placeholder and scope |
| `DATA.md` | Data tiers, manifest schema, storage law, bundle profiles |
| `COSTS.md` | Free-tier limits (Colab/Kaggle/Drive/Actions/LFS) |
| `Makefile` | Targets: `all`, `binary`, `native`, `native-kernel`, `test`, `demo`, `gate3`..`gate6`, `purity`, `coverage`, `bench`, `size`, `clean-local`, `docs`, `bundle`, `compile`, `verify`, `nightly` |
| `.gitignore` | Ignores caches, `.coverage`, `dist/`, `build/`, `bundle/`, logs, native binaries |
| `fluidfly_cli.py` | CLI entry for zipapp/native executable (`version`, `demo`, adapter dispatch) |
| `params/fluidfly-1.0.json` | Schema-v3 default parameter file (all tunables) |
| `params/README.md` | Parameter-file contract and strict validation rules |
| `core/` | Pure simulation core (see below) |
| `ports/` | Interfaces, conformance kit, in-repo port implementations |
| `adapters/` | Five front-ends/consumers (see below) |
| `plugins/` | Optional genetics/items/economy/power/reproduction/exploration/native accelerator |
| `data/` | Manifest, verified fetch, deterministic CSR compiler |
| `scripts/` | Task runner, bundle puller, size/clean/docs tools, binary/kernel/native builders |
| `tools/` | Purity gate, CI, demos, baselines, coverage, benchmark, parameter reference |
| `tests/` | Standard-library `unittest` suite (199 tests) |
| `docs/` | Detailed scheme/report/guide documents (see below) |
| `notebooks/` | Colab/Jupyter notebooks for compile and baseline |
| `native/` | `fast_tracers.c` optional native tracer kernel source |
| `artifacts/` | Gitignored run outputs (logs, snapshots, compiled shards, demos) |
| `logs/` | Gitignored bundle/verify logs |
| `bundle/` | Gitignored raw dataset/repo cache (not committed) |

### `core/` — pure simulation core

| Path | What it does |
|---|---|
| `core/manifest.json` | Allowed stdlib imports, empty dependency list, forbidden prefixes; purity contract |
| `core/README.md` | Core contract and module status table |
| `core/math/rng.py` | PCG64 XSL-RR 128/64, SHA-256 partitioned stream derivation, deterministic Gaussian (software ln + Acklam inverse CDF), bounded integers, state snapshot |
| `core/config/schema.py` | Schema v3 dataclasses (`GridConfig`, `TimeConfig`, `PhysicsConfig`, `InvariantConfig`, `AgentsConfig`, `BrainConfig`, `CouplingConfig`, `ScalarConfig`, `RecordConfig`, `Config`), strict validation, v0/v1/v2 -> v3 migration, `PARAMETER_REFERENCE` |
| `core/field/grid.py` | `ScalarGrid` deterministic mass and little-endian serialization |
| `core/field/lbm.py` | D3Q19 BGK LBM: equilibrium, collision, periodic streaming, optional Guo forcing, macroscopics, vorticity, Q-criterion, 3D periodic Jacobi pressure sweeps + residual, `cores_above`, state/restore |
| `core/field/invariants.py` | Typed errors (`InvariantError`, `TauViolation`, `CFLViolation`, `DiffusionNumberViolation`, `MassDriftViolation`) and checks |
| `core/agents/tracers.py` | `Tracer`, `TracerSystem`: `x += u*dt + sqrt(2Ddt)N(0,1)`, periodic bounds, centroid/spread, state restore |
| `core/brain/graph.py` | `CSRGraph` (canonical CSR, fan-in normalization, degree-matched shuffle, uniform random), `surrogate_graph`, compiled artifact loader (`load_compiled_artifact`) |
| `core/brain/lif.py` | `LIFParams`, `LIFNetwork`: conductance/current modes, refractory period, spike-driven sparse propagation, state restore |
| `core/brain/substrate.py` | `NeuralSubstrate` ABC, `BrainClock` (240 Hz accumulator), `SurrogateSubstrate`, `ShiuSubstrate`, `FullCNSSubstrate` (15 ms decimation), `EonBridgeSubstrate`, `make_substrate` |
| `core/brain/circuits.py` | `SparseKC` novelty, `CentralComplex` heading, `TDAgent` TD(lambda), `DescendingReadout`, `BrainController` |
| `core/brain/plasticity.py` | Optional trace-based plasticity (off by default, `NON_BIOLOGICAL = True`) |
| `core/brain/baselines.py` | `ConnectomeController`, `ShuffledController`, `RandomController`, `MLPController` (equal parameter count), `run_benchmark`, `format_benchmark_table`, `parity_check` |
| `core/brain/backends/*/README.md` | Backend docs with verbatim caveat list |
| `core/coupling/bridge.py` | `Bridge` ABC, `LinearBridge`, `SaturatingBridge`, `make_bridge` |
| `core/coupling/forces.py` | `ForceAssembler`: force equation, clamp counting |
| `core/scalar/field.py` | `ScalarField`: conservative upwind advection + diffusion + decay, deposits, state bytes |
| `core/sim/bus.py` | `EventBus`: publish to canonical log then notify listeners in order |
| `core/sim/engine.py` | `Engine`: deterministic tick loop, invariants, closed loop, input tape, state dict/restore, state hash |
| `core/record/event_log.py` | `Event`, `EventLog`: canonical JSONL, SHA-256, non-finite rejection |
| `core/record/tape.py` | `InputTape`, `TapeEntry`: timestamped input record/replay, canonical JSONL |
| `core/record/snapshot.py` | `SnapshotStore`: content-addressed `<sha256>.json`, v2 wrapper with state_hash + attribution, v0/v1 migration, reload hash check |
| `core/record/metrics.py` | `MetricSample`, `BoundedMetricQueue` (non-blocking, dropped counter), `MetricSink` protocol, `MetricRecorder` bus listener |
| `core/record/attribution.py` | `ATTRIBUTION_TEXT` (CC BY 4.0 FlyWire attribution) |

### `ports/` — contracts and in-repo implementations

| File | Contents |
|---|---|
| `ports/renderer.py` | `Frame`, `Renderer` protocol, `NullRenderer`, `TextRenderer`, `CanvasRenderer` |
| `ports/input.py` | `InputEvent`, `NullInput`, `ScriptedInput`, `TapeInput` |
| `ports/clock.py` | `FixedClock`, `SteppingClock` |
| `ports/content_pack.py` | `StaticContentPack`, `MemoryContentPack` |
| `ports/storage.py` | `MemoryStorage`, `FileStorage` (reject absolute/`..`) |
| `ports/metric_sinks.py` | `NullMetricSink`, `MemoryMetricSink`, `StdoutMetricSink`, `CsvMetricSink`, `JsonlMetricSink`, `ParquetMetricSink` (attribution headers on each) |
| `ports/conformance.py` | `check_renderer`, `check_input`, `check_clock`, `check_content_pack`, `check_storage`, `check_metric_sink`, `sample_frame` |
| `ports/__init__.py` | Re-exports all port APIs |

### `adapters/` — front-ends (launch from config, no rebuild)

| Path | What it does / how to run |
|---|---|
| `adapters/common.py` | Config loader with optional closed-loop defaults, `build_frame`, `frame_to_dict`, event line helper |
| `adapters/__main__.py` | Dispatcher: `python -m adapters <headless|tui|web|game|notebook> ...` |
| `adapters/headless/runner.py` | Scenario runner: config, optional tape, snapshot dir, event log output, metrics table, exit codes (0/2/3/4) |
| `adapters/tui/tui.py` | ASCII density heatmap, metrics/log pane, optional ANSI animation |
| `adapters/web/server.py` | Stdlib `ThreadingHTTPServer` + HTML/JS dashboard: Re, nu, rendezvous rate, latency histogram, reward, live event log, field canvas, replay scrubber, `/api/state`, `/api/frame`, `/api/events`, `/api/step` |
| `adapters/game/creature_sim.py` | 40-gene genomes, creatures with bodies/metabolism/energy/currency, market force-term items, terrain/resources/obstacles, novelty-driven exploration via `SparseKC`, soft carrying capacity, refugia/extinction, player-driven plasticity cost proportional to delta |
| `adapters/notebook/adapter.py` | `MarkdownRenderer` (conforms to Renderer), `run_notebook`; fifth-adapter worked example |
| `adapters/*/README.md` | Per-adapter contract and commands |

### `plugins/` — optional, never imported by core

| File | What it does |
|---|---|
| `plugins/genetics.py` | `Genome` (40 genes + ranges), `PleiotropyTable` (many-to-many gene->trait), `random_genome`, `mutation_kernel`, `plasticity_cost` (delta-scaled), `plasticity_step` |
| `plugins/items.py` | 40-item `ITEM_CATALOG`, `ItemSpec`, `fluidfly-item-v1` wire format, overlap rules (`additive`/`max`/`replace`), `overlap_force_terms`, `apply_item_to_genome` (no inventory) |
| `plugins/economy.py` | `FAUCETS`, `SINKS`, `AntiIdleFarm` diminishing returns, `CurrencyLedger`, `Market` (40 items, genome edits, trade log) |
| `plugins/power.py` | Five `POWER_TRACKS` + `HARD_COUNTERS`, `PowerTrack`, `PowerSystem` |
| `plugins/reproduction.py` | `CarryingCapacity` soft logistic probability with floor, `Refugia`, `ExtinctionManager` (clade-at-zero, explicit reseed only) |
| `plugins/exploration.py` | `NoveltyExplorer` visit-count novelty, weighted neighbor choice, no waypoints |
| `plugins/native_tracers.py` | Optional ctypes wrapper `NativeTracerSystem` around `native/fast_tracers.{dll,so,dylib}`, bit-identical to Python tracer reference |
| `plugins/README.md` | Plugin contracts and tests |

### `data/`, `scripts/`, `tools/`

| Path | What it does |
|---|---|
| `data/manifest.yaml` | Single source of truth: verified files (URL, license, per-entry retrieved date, SHA-256, size, tier, consumers, profiles) and repos |
| `data/manifest.py` | Manifest loader/validator (PyYAML optional, stdlib `mini_yaml` fallback), `check_commercial` (refuses CC BY-NC), `is_noncommercial_license`, profile selection |
| `data/fetch.py` | SHA-256 verified, resumable Range download, retry/backoff, hash-only verification, typed errors |
| `data/compile.py` | Deterministic connectome -> CSR float32 compiler: FlyWire v783 Parquet, MaleCNS v1.0 Arrow IPC (`arrow-malecns`), BANC v888 Arrow IPC (`arrow-banc`), CSV fixtures; per-post fan-in normalization, shards, 20x ratio gate, `--resume`, `--commercial`, attribution header |
| `scripts/ff.py` | Cross-platform task runner (`test`, `binary`, `native`, `native-kernel`, `demo`, `gate3`..`gate6`, `purity`, `coverage`, `bench`, `size`, `clean-local`, `docs`, `bundle`, `fetch`, `compile`, `verify`, `nightly`) |
| `scripts/pull_core_bundle.py` (+ `.ps1`, `.sh`) | Cross-platform verified bundle puller, logs, `BUNDLE_MANIFEST.json` |
| `scripts/size.py` | Storage ceilings report (tracked files <= 5 MB, repo <= 200 MB, LFS <= 900 MB, release asset <= 2 GB) |
| `scripts/clean_local.py` | Removes scratch bundle/cache/artifacts safely |
| `scripts/gen_params_doc.py` | Generates `docs/PARAMETERS.md` from `params/fluidfly-1.0.json`; `--check` for CI |
| `scripts/gen_api_doc.py` | Generates `docs/API_REFERENCE.md` from public docstrings/signatures; `--check` for CI |
| `scripts/build_binary.py` | Offline stdlib zipapp `dist/fluidfly.pyz` with embedded default params |
| `scripts/build_native.py` | Optional PyInstaller onefile native executable `dist/native/fluidfly(.exe)` |
| `scripts/smoke_native.py` | Runs `version` and `demo --ticks 5` on the native executable |
| `scripts/build_fast_tracers.py` | Compiles `native/fast_tracers.c` via `$CC` / `python -m ziglang cc` / gcc / clang |
| `native/fast_tracers.c` | C implementation of PCG64 + deterministic Gaussian + tracer advection/diffusion (bit-identical to Python) |
| `tools/check_core_purity.py` | AST + manifest purity gate |
| `tools/check_docstrings.py` | Q2 audit: public API docstrings (modules, top-level symbols, core public methods) and package README contracts |
| `tools/workflow_audit.py` | Q5 audit: checks the last 5 completed main runs of all six workflows via `gh` (or `--from-json` for offline reports) |
| `tools/ci.py` | Local CI: purity, tests, Gate 1 demo, size |
| `tools/coverage_check.py` | Coverage gate using coverage.py (core >= 80%, overall >= 60%) |
| `tools/bench_tracers.py` | Pure-Python and native tracer throughput benchmark; exits 0 on 1e6/s floor |
| `tools/gate1_demo.py` | Deterministic twin-run proof (events, log hash, state hash) |
| `tools/gate3_demo.py` | 60 s closed-loop demo |
| `tools/gate3_baselines.py` | Four-controller benchmark table + eon/shiu parity (R-track CI job) |
| `tools/gate4_demo.py` | Tape record/replay + snapshot write/reload/continuation |
| `tools/gate5_demo.py` | Port conformance + all five adapters smoke launch |
| `tools/gate6_plugins_demo.py` | E1-E11 plugin/economy/evolution demonstration |
| `tests/test_*.py` | 199 tests across RNG, config, purity, field, agents, brain, coupling, replay, snapshots, metrics, ports, adapters, game, plugins, baselines, binary, native kernel, docs |

### `docs/`

| File | What it covers |
|---|---|
| `docs/COMPLETE_GUIDE.md` | This file |
| `docs/RESEARCH_NOTES.md` | Similar projects, research findings, and what was adopted |
| `docs/PARAMETERS.md` | Generated parameter reference from schema/params |
| `docs/API_REFERENCE.md` | Generated API reference: every public module, class, function, and method with signature + docstring (`scripts/gen_api_doc.py --check` in CI) |
| `docs/FULL_PROFILE_RUN.md` | Verified `full`-profile fetch log, throttling workaround, and real MaleCNS/BANC compile measurements |
| `docs/SIGN_OFFS.md` | Pending external sign-offs (A7, S10, S11, Q5, Z2) and how to close them |
| `docs/ADAPTERS.md` | Port conformance kit + recipe for adding a sixth adapter |
| `docs/GATE_REPORT.md` | Gate 2 report |
| `docs/GATE_REPORT_GATE3.md`, `GATE4`, `GATE5`, `GATE6` | Per-gate reports |
| `docs/GATE3_SCHEME.md`, `GATE5_SCHEME.md`, `GATE6_SCHEME.md` | Detailed subsystem schemes |
| `docs/WORKLOG.md` | Chronological engineering log |
| `docs/AI_HANDOFF.md` | Copy-paste handoff summary for another AI/engineer |

---

## 3. Installation

### Required

- **Python 3.11+** (tested 3.15.2; CI matrix 3.11-3.13 on Ubuntu/Windows/macOS)
- **git** (to clone; optional if you have the archive)
- No third-party package is required for core, tests, ports, adapters, or plugins.

### Optional tools (only for specific features)

| Tool | Install | Used for |
|---|---|---|
| `coverage` | `python -m pip install coverage` | Q1 coverage gate (`tools/coverage_check.py`, CI `coverage` job) |
| `pyarrow` | `python -m pip install pyarrow` | Parquet compile input and `ParquetMetricSink` (tests skip if absent) |
| `pyinstaller` (6.22.3) | `python -m pip install pyinstaller` | Native standalone executable (`scripts/build_native.py`) |
| `ziglang` (0.17.1) or gcc/clang | `python -m pip install ziglang` | Native C tracer kernel (`scripts/build_fast_tracers.py`) |
| `make` | OS package manager | Convenience targets; `python scripts/ff.py <target>` works without make |
| `gh` | optional | Nightly release upload / CI inspection |

### Windows (cmd / PowerShell)

```bat
git clone https://github.com/BountyHunterCrypto/fluidfly.git
cd fluidfly
python scripts/ff.py test
```

PowerShell bundle pull:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\pull_core_bundle.ps1 --profile core
```

### Linux / macOS

```bash
git clone https://github.com/BountyHunterCrypto/fluidfly.git
cd fluidfly
python3 scripts/ff.py test
# or: make test
sh scripts/pull_core_bundle.sh --profile core
```

No network is needed for tests, demos, zipapp build, or the pure-Python engine.
`scripts/ff.py test` runs purity, all tests, Gate 1/3/4/5 demos, Gate 6 plugins
demo, baselines, parameter-doc check, and size ceilings.

---

## 4. How to use it

### 4.1 Run everything locally

```bash
python scripts/ff.py test          # full local gate
python scripts/ff.py purity        # core purity only
python tools/check_docstrings.py   # Q2 public docstring + README contract audit
python scripts/ff.py coverage      # coverage floors (needs coverage.py)
python scripts/ff.py bench         # tracer throughput (native if built)
python scripts/ff.py size          # storage ceilings
python scripts/ff.py clean-local   # remove bundle/cache/artifacts scratch
```

### 4.2 Build artifacts

```bash
python scripts/ff.py binary        # dist/fluidfly.pyz (offline zipapp)
python dist/fluidfly.pyz version
python dist/fluidfly.pyz demo --ticks 5

# Prebuilt release assets (v0.6.3+): zipapp + Linux/Windows/macOS native executables
gh release download v0.6.3 --repo BountyHunterCrypto/fluidfly

python scripts/ff.py native        # dist/native/fluidfly(.exe) via PyInstaller
python scripts/smoke_native.py

python scripts/ff.py native-kernel # native/fast_tracers.{dll,so,dylib}
python -m unittest tests.test_native_tracers -v
```

### 4.3 Run the five adapters

```bash
# a) Headless scenario runner
python -m adapters headless --config params/fluidfly-1.0.json --ticks 200 \
    --out artifacts/run.jsonl --closed-loop

# b) TUI (ASCII heatmap + metrics + event log; optional ANSI animation)
python -m adapters tui --config params/fluidfly-1.0.json --ticks 100 --every 20

# c) Web dashboard (http://127.0.0.1:8000; charts + field + replay scrubber)
python -m adapters web --config params/fluidfly-1.0.json --port 8000 --ticks 60

# d) Creature sim (genomes, metabolism, market, exploration, refugia)
python -m adapters game --config params/fluidfly-1.0.json --seed 42 --ticks 200
python -m adapters game --closed-loop --ticks 200

# e) Notebook / Markdown adapter
python -m adapters notebook --config params/fluidfly-1.0.json --ticks 50
```

Web API: `GET /`, `GET /api/state`, `GET /api/frame?tick=N`,
`GET /api/events?since=N`, `POST /api/step {"ticks": N}`.

### 4.4 Scripted input, replay, snapshots

```python
from core.config import load_config
from core.record import InputTape, SnapshotStore
from core.sim import Engine

cfg = load_config("params/fluidfly-1.0.json")

# Record a run with external inputs
eng = Engine(cfg, record_inputs=True)
eng.queue_input("inject_force", {"fx": 0.001, "fy": 0.0, "fz": 0.0})  # applies next tick
eng.run(200)
eng.tape.write("artifacts/tape.jsonl")

# Replay byte-identically
replay = Engine(cfg, tape=InputTape.from_file("artifacts/tape.jsonl"))
replay.run(200)
assert replay.events.to_bytes() == eng.events.to_bytes()

# Snapshot and reload
store = SnapshotStore("artifacts/snapshots")
ref = store.write(eng)
restored = Engine(cfg)
store.load_into(restored, ref["address"])
assert restored.state_hash() == eng.state_hash()
```

Typed inputs: `set_tau {tau}`, `ramp_tau {delta}`, `inject_force {fx,fy,fz}`
(one-shot uniform lattice force next tick), `deposit_scalar {cell, amount}`
(requires scalar enabled).

### 4.5 Data bundle and compile (optional, network heavy)

```bash
python scripts/ff.py bundle --profile core    # ~1.77 GB incl. repos, gitignored
python scripts/ff.py compile --subset 20000   # deterministic CSR shard, 37.4x smaller
python data/compile.py --resume --subset 20000 --out artifacts/compiled/flywire_v783_n20000
                                              # resume: reuse valid existing shards, stream only missing ones
python data/compile.py --input-format arrow-banc --subset 20000 --out artifacts/compiled/banc_v888
                                              # BANC v888 edgelist/meta (Arrow IPC)
python data/compile.py --input-format arrow-malecns --subset 20000 --out artifacts/compiled/malecns_v1_0
                                              # MaleCNS v1.0 weights/annotations (Arrow IPC)
python scripts/ff.py fetch --hash-only --id flywire_v783_root_ids
python scripts/ff.py verify                   # stream-verify manifest hashes
python data/compile.py --commercial ...       # refuses CC BY-NC manifest entries
```

Profiles: `minimal` (~104 MB), `core` (adds canonical connections, root IDs,
annotations, repos), `full` (adds MaleCNS v1.0/BANC v888 verified entries and
repos), `repos` (repos only).

### 4.6 Use the brain backends directly

```python
from core.math import derive_stream
from core.brain import make_substrate, run_benchmark, format_benchmark_table

sub = make_substrate("surrogate", 64, derive_stream(42, "brain"))
spikes = sub.step([900.0] * 64)      # drive in mV/s; returns spiking neuron indices
print(sub.name, sub.n_neurons, sub.total_spikes, sub.time_s)

print(format_benchmark_table(run_benchmark(seed=123)))
```

Backends: `surrogate` (zero downloads, default), `shiu` (conductance LIF),
`full-cns` (15 ms decimation; pass a compiled CSR graph or set
`brain.full_cns_artifact`), `eon-bridge` (clean-room current-LIF bridge).

### 4.7 Use the plugins

```python
from core.math import derive_stream
from plugins import (random_genome, CurrencyLedger, Market, catalog, to_wire,
                     PowerSystem, CarryingCapacity, Refugia, ExtinctionManager,
                     NoveltyExplorer)

rng = derive_stream(7, "demo")
genome = random_genome(rng)
ledger = CurrencyLedger(balance=10.0)
market = Market()
genome, wire = market.buy(ledger, genome, "item_00", tick=1)  # edits genome, no inventory
```

---

## 5. Configuration (schema v3)

Default file: `params/fluidfly-1.0.json`. Full field table: `docs/PARAMETERS.md`.
Strict validation rejects unknown/missing keys, wrong types, booleans-as-ints,
non-finite numbers, `tau <= 0.5`, `tau` outside `[tau_min, tau_max]`, CFL > 1,
diffusion number > 1/6, and future schema versions with typed `ConfigError`.
Legacy v0/v1/v2 files migrate forward with recorded steps.

| Section | Key fields | Notes |
|---|---|---|
| top | `schema_version` (3), `seed`, `meta` | master seed drives partitioned PCG64 streams |
| `grid` | `nx`, `ny`, `nz`, `dx_m` | default 6x6x6, dx 1.0 m |
| `time` | `dt_s`, `max_ticks`, `sample_every` | dt 0.05 s; no wall clock |
| `physics` | `tau`, `tau_min`, `tau_max`, `u_max_m_s`, `diffusion_m2_s`, `pressure_sweeps`, `q_threshold_s2` | tau 0.62, ramp [0.51, 2.0], 3 pressure sweeps |
| `invariants` | `enabled`, `mass_drift_tolerance` | checked every tick when enabled |
| `agents` | `enabled`, `count`, `sense_radius_m` | disabled by default |
| `brain` | `enabled`, `backend`, `n_neurons`, `subsample`, `full_cns_artifact`, `kc_cells`, `kc_k`, `clock_hz`, `decimation_ms`, `fan_in_normalization`, `plasticity_enabled`, `drive_gain` | disabled by default; clock 240 Hz |
| `coupling` | `enabled`, `bridge`, `alpha`, `beta`, `gamma`, `sensory_gain`, `readout_gain`, `force_scale`, `max_force`, `reward_gamma`, `reward_lambda`, `reward_eta` | requires brain + agents when enabled |
| `scalar` | `enabled`, `source_cell`, `sink_cell`, `deposit_every`, `deposit_amount`, `delivery_threshold`, `decay_per_tick` | disabled by default |
| `record` | `event_log_format`, `hash_every` | canonical `fluidfly-eventlog-v1` |

All Gate 3/4 features are off by default so Gate 1/2 logs/behavior are unchanged.

---

## 6. Outputs, logs, and formats

| Output | Format | How to read |
|---|---|---|
| Event log | Canonical JSONL: `{"data":...,"kind":...,"seq":N,"tick":T}`; first event `run_start` includes seed/schema/grid/attribution | `core.record.EventLog`, `engine.events.to_bytes()/sha256_hex()`, headless `--out` |
| Input tape | Canonical JSONL: `{"data":...,"kind":...,"seq":N,"tick":T}` | `InputTape.from_file`, `engine.tape.write` |
| Snapshot | `<sha256>.json` v2 wrapper: `format_version`, `hash_algorithm`, `attribution`, `state_hash`, `state` | `SnapshotStore.read/load_into`; content address = SHA-256 of wrapper |
| Metrics | `MetricSample(tick, name, value)`; sinks: stdout lines, CSV (attribution comment + header), JSONL (attribution header + samples), Parquet (schema metadata) | `ports/metric_sinks.py`; queue drops counted in `BoundedMetricQueue.dropped` |
| Compiled data | `artifact.json` + `shard_00000/{meta.json,neuron_ids.bin,csr_indptr.bin,csr_indices.bin,csr_data.bin}` little-endian int32/float32, attribution header | `CSRGraph.from_compiled_artifact` / `load_compiled_artifact` |
| Web dashboard | HTML/JS canvas + JSON endpoints | `python -m adapters web`, browser |
| Demo artifacts | `artifacts/gate1_run_{a,b}.jsonl`, `gate3_demo.json`, `gate3_baselines.json`, `gate4_tape.jsonl`, `gate4_snapshots/`, `game_metrics.json`, `nightly-report.json` | Gitignored |

---

## 7. Testing, CI, and gates

- Local: `python scripts/ff.py test` (199 tests + demos + params + size), or
  `python -m unittest discover -s tests -v`.
- CI workflows in `.github/workflows/`:
  - `ci.yml` — 3 OS x 3 Python matrix (purity, tests, gate1 demo)
  - `pr.yml` — `surrogate-only gate` (purity, tests, Gate 1 + Gate 5 + Gate 6
    demos, offline zipapp build/run, params check, size), `coverage floors`,
    `native-binary` matrix (PyInstaller build + smoke), `native-kernel` (ziglang
    build + bit-identical tests + Q4 floor), `shuffled-wiring A/B` baselines
  - `nightly.yml` — real-data bundle pull, demo, prune, upload report asset
  - `verify.yml` — weekly manifest hash drift check (opens an issue only on
    integrity mismatch, exit 2; network failures annotate a warning)
  - `docs.yml` — parameter docs check, public docstring/README audit, storage ceilings
  - `release.yml` — on `main` pushes or manual dispatch: builds the offline
    zipapp and native executables on Ubuntu/Windows and smoke-tests them; on
    `v*` tags it also builds macOS (scarce hosted runners), smoke-tests it,
    and publishes all assets as a GitHub release
- Branch protection on `main` requires all seven PR jobs, strict checks, linear
  history, no force pushes/deletions (admins can bypass).
- Gate definitions: `GATES.md`; live status: `GATE_STATUS.md`.

---

## 8. Known limitations / troubleshooting

| Symptom | Cause / fix |
|---|---|
| `make` not found on Windows | Use `python scripts/ff.py <target>`; Makefile is for systems with make |
| `no C compiler found` building native kernel | `python -m pip install ziglang` (or install gcc/clang) then rerun `scripts/build_fast_tracers.py` |
| `PyInstaller is not installed` | `python -m pip install pyinstaller`; PyInstaller cannot cross-compile — build on target OS |
| `ModuleNotFoundError: coverage` | `python -m pip install coverage`; only needed for `tools/coverage_check.py` |
| `ParquetMetricSink requires optional dependency pyarrow` | `python -m pip install pyarrow`; other sinks work without it |
| Native executable missing params/adapters | Pass `--config PATH` when running from zipapp; PyInstaller build bundles params and submodules |
| `CFLViolation`/`MassDriftViolation`/`DiffusionNumberViolation` | Hard invariants fired; reduce forcing/raise tau/reduce dt per error message; do not bypass |
| `TapeError: replay missed input` | Tape entries must be non-decreasing tick and replayed from tick 0 with same config |
| `SnapshotError: content address mismatch` | Snapshot file was renamed/edited; use `SnapshotStore` to write, do not tamper |
| Full CNS artifact missing | Pull bundle and run `data/compile.py`; set `brain.backend: "full-cns"` and `brain.full_cns_artifact` path |

### Explicitly not done / blocked

1. **A7 independent fifth-adapter sign-off** — `docs/ADAPTERS.md` and
   `adapters/notebook` exist; needs a person who has not read core source to
   follow the docs and sign off.
2. **Full CNS tables** - MaleCNS v1.0 and BANC v888 meta/edgelist entries are in
   `data/manifest.yaml` with hashes/dates. Compile adapters exist
   (`--input-format arrow-malecns|arrow-banc`); a real 20k-neuron BANC shard
   was compiled deterministically (334.07x ratio, loads into `full-cns`); a
   real MaleCNS v1.0 20k-neuron shard compiled deterministically (2,549,551
   nnz, 51.64x, artifact SHA-256 `15e0d4da...`, loads into `full-cns`). The
   `full` profile was pulled end to end for the 11 manifest files then listed
   (all cached and SHA-256-verified). FlyWire v783 harmonized synapse Parquet
   (`fafb_783_synapses.parquet`) and skeleton table
   (`sk_lod1_783_healed_ds2.parquet`) were SHA-256-verified and added to the
   manifest on 2026-12-22 (13 manifest files total); canonical raw Zenodo
   `flywire_synapses_783.feather` and the per-synapse point tables remain
   unlisted.
3. **S11 service account scoping; Z2 independent fresh-reader sign-off.**
   (S10 observed on 5 green verify runs, Q5 audit passes for all six workflows,
   clean-clone quickstart automated run passed on `d2c7171`, S6 compile resume
   and P9 degradation latency are implemented, Z5 is satisfied by the explicit
   README experimental marking, Z6 is satisfied by tag `v0.6.3` and its GitHub
   release assets.)
5. **Native build tools are optional** - PyInstaller and ziglang/gcc/clang are
   needed for native exe/kernel; without them offline `make` builds the zipapp
   and pure Python runs at ~122k tracer-steps/sec (native kernel 13-17.5M/s).
