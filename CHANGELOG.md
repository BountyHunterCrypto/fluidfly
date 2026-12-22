# Changelog

All notable changes to FLUIDFLY are documented here. Format follows Keep a Changelog; versions follow SemVer once the engine reaches Gate 6.

## [Unreleased]

### Added

- `scripts/gen_api_doc.py` -> generated `docs/API_REFERENCE.md` (every public module, class, function, method with signature + docstring); `--check` wired into `scripts/ff.py test`, `docs.yml`, and `tests/test_tools.py`.
- `docs/FULL_PROFILE_RUN.md`: verified `full`-profile fetch log (all 10 manifest files cached + SHA-256 verified), 16-thread HTTP Range workaround for the throttled 1.05 GB MaleCNS weights file, and real deterministic compiles: BANC v888 20k (125,750 nnz, 334.07x, artifact `6f0c8d8e...`) and MaleCNS v1.0 20k (2,549,551 nnz, 51.64x, artifact `15e0d4da...`), both loading/running in `full-cns`.
- `docs/SIGN_OFFS.md`: exact steps and evidence for pending external items (A7, S10, S11, Q5, Z2).
- `tools/workflow_audit.py`: Q5 audit over `gh run list --branch main` (or `--from-json`), reporting the last 5 completed runs per workflow; exits 0 only when all six have 5 consecutive green runs. Unit-tested in `tests/test_tools.py`.
- `release.yml` also builds the zipapp + Linux/Windows native executables on `main` pushes and manual dispatches (publishing and macOS build happen on `v*` tags), so routine main runs avoid scarce macOS hosted runners that were being cancelled.
- Workflow regression test (`tests/test_tools.py`) asserting six workflows, drift-only verify issue logic, and release asset publishing.
- 199 tests total (coverage core 91.97%, overall 88.47%).
- Full-profile manifest expansion (2026-12-22): FlyWire v783 harmonized synapse Parquet (`fafb_783_synapses.parquet`, 2,043,922,885 bytes, SHA-256 `9cb571e0...12f2230`) and FlyWire v783 skeleton table (`sk_lod1_783_healed_ds2.parquet`, 5,355,543,468 bytes) were fully streamed, SHA-256 verified, and added under `profiles: [full]` (manifest now 13 files: 6 core + 7 full). The canonical raw Zenodo `flywire_synapses_783.feather` (9.49 GB), MaleCNS `syn-points`, and BANC `synapses_v3_enriched.parquet` remain unlisted. Historical "all 10 manifest files" counts in full-profile docs corrected to 11.

## [0.6.3] - 2026-12-21 - MaleCNS/BANC compile adapters, Q2 audit, release workflow

### Added

- **Workflows:** `docs.yml` (parameter docs, public docstring/README audit, storage ceilings) and `release.yml` (on `v*` tags or manual dispatch: builds offline zipapp + native executables on Ubuntu/Windows/macOS, smoke-tests them, and publishes them as GitHub release assets).
- **`tools/check_docstrings.py`** and 56+ missing public docstrings across `core/ports/plugins/adapters`.
- **MaleCNS v1.0 and BANC v888 compile adapters:** `data/compile.py --input-format arrow-malecns` streams MaleCNS `body_pre/body_post/weight` Arrow IPC weights with `bodyId` annotations; `--input-format arrow-banc` streams BANC `pre/post/norm` (fallback `count`) edgelist with `banc_888_id` meta. Digit-string BANC ids become int64 `neuron_ids.bin`; per-format CC BY attribution in artifact/shard metadata; `--resume` supported. Tested with synthetic Arrow IPC fixtures (`tests/test_compile.py::test_arrow_malecns_and_banc_adapters`).
- **Q2 docstring audit:** `tools/check_docstrings.py` checks module docstrings, public top-level symbols across `core/ports/plugins/adapters`, public methods of public core classes, and README contracts for every package directory. All gaps closed (56 core methods + protocol/plugin/adapter docstrings). Wired into `scripts/ff.py test`, PR gate, and `tests/test_tools.py`.
- **Verify workflow drift-only issues:** `verify.yml` opens a drift issue only when `data/fetch.py` exits 2 (integrity mismatch); network/transport failures (exit 3) are annotated without opening a false drift issue. `_stream_url` now retries transport failures and raises typed `DownloadError`; `tests/test_fetch.py` asserts exit codes 2 vs 3.
- **P9 cross-platform fix:** probe starts off the stagnation point and targets 0.2 m (7/8/9/16 ticks for tau 0.51/0.55/0.62/0.80), removing a Linux-only libm 1-ulp flake.

### Changed

- Version 0.6.3 across `fluidfly_cli.py`, tests, zipapp, native executable, and current-state docs.
- `docs/COMPLETE_GUIDE.md` and `docs/RESEARCH_NOTES.md` added (complete file/module/architecture/install/usage manual and comparable-project research notes).
- `DATA.md` documents all four compile input formats and commands.

## [0.6.2] - 2026-12-21 - Attribution headers on every export (L5)

### Added

- `core/record/attribution.py` `ATTRIBUTION_TEXT`; included in `run_start` event data, snapshot v2 wrappers, and metric sink headers/comments/metadata (stdout, CSV, JSONL, Parquet).
- Tests: `test_attribution_header_on_event_log_snapshot_metrics`, snapshot attribution, metric header assertions.
- Updated `adapters/game/README.md` to match the current E3-E11 implementation (soft capacity, novelty exploration, force-term items, no inventory, refugia/extinction).

### Changed

- Gate 1 event log SHA-256 updated to `20039a37...` (162,471 event bytes) due to attribution in `run_start`; twin determinism still byte-identical.
- Version synced to 0.6.2 across `fluidfly_cli.py`, zipapp, native executable, tests, and docs.
- `tools/coverage_check.py --show-files` no longer divides by zero on empty/statement-free modules.
- L3 boundary assertion: `tests/test_binary.py` verifies the zipapp contains only original FLUIDFLY packages and never `bundle`, `repos`, or `native` scratch (no GPL source packaged).
- S6 compile resume: `data/compile.py --resume` reuses verified valid shards without re-streaming them; test proves only missing shards are compiled and output is byte-identical.
- P9 degradation latency probe: `tools/bench_degradation.py` + `tests/test_degradation.py`; tracer latency in a decaying vortex rises with tau (7/8/9/16 ticks to 0.2 m for 0.51/0.55/0.62/0.80) while tau 2.0 stays alive and mass-conserving. Wired into `scripts/ff.py test` and PR gate.

## [0.6.1] - 2026-12-21 - Native executable + native tracer kernel

### Added

- `scripts/build_native.py` (PyInstaller 6.22.3, Python 3.8-3.15): builds standalone native `dist/native/fluidfly(.exe)`; `scripts/smoke_native.py`; `make native` / `scripts/ff.py native`; CI `native-binary` matrix Ubuntu/Windows/macOS.
- `native/fast_tracers.c` + `scripts/build_fast_tracers.py` (ziglang/gcc/clang) + `plugins/native_tracers.py` (ctypes): bit-identical PCG64/Acklam tracer kernel; measured **13-17.5M tracer-steps/sec** on repeated single-core runs (initial 5,770,835/s under load; Q4 1e6 floor PASS; pure-Python fallback ~122k/s). CI `native-kernel` job builds, runs `tests/test_native_tracers.py`, and runs `tools/bench_tracers.py`.
- `tools/bench_tracers.py` reports both pure-Python and native rates and exits 0 when the floor is met.

## [0.6.0] - 2026-12-21 - Gate 6 hardening

### Added

- **Offline executable:** `scripts/build_binary.py` builds `dist/fluidfly.pyz` (stdlib zipapp, embedded default params), `fluidfly_cli.py`, `make binary`, `make all` builds binary before tests/demo; `tests/test_binary.py`.
- **Coverage gate:** `tools/coverage_check.py` (coverage.py) enforces core >= 80%, overall >= 60% (measured core 91.96%, overall 88.45% with 193 tests); `pr.yml` `coverage` job; `make coverage`.
- **Economy/evolution contracts (E3-E11):** named faucets/sinks + anti-idle rule, item wire format + overlap rules, five power tracks with counters, soft carrying capacity (no hard cap), novelty-driven exploration via `SparseKC`, genome-editing market items (no inventory), extinction/refugia/reseed behavior; `tests/test_game.py` expanded.
- **Optional plugins (`plugins/`):** `genetics.py` (40 genes, ranges, mutation kernel, pleiotropy, delta-scaled plasticity), `items.py` (40 force-term items, `fluidfly-item-v1` wire format, additive/max/replace overlap, genome-editing pickup), `economy.py` (named faucets/sinks, anti-idle-farm, 40-item market), `power.py` (five tracks + hard counters), `reproduction.py` (soft carrying capacity, refugia, extinction manager), `exploration.py` (novelty-driven choice). Core never imports plugins. `tests/test_plugins.py` (14 tests), `tools/gate6_plugins_demo.py`, `scripts/ff.py gate6`, `make gate6`, and a PR gate step.
- **Full CNS manifest (`full` profile):** verified SHA-256 + size + CC-BY-4.0 + per-entry `retrieved` date for MaleCNS v1.0 weights/annotations/neurotransmitters and BANC v888 meta and v3 edgelist; `retrieved` is now a required validated field for every file and repo entry. FlyWire v783 synapse and skeleton tables are not listed yet: network throttling stalled their streams, partial bytes were discarded, and no unverified hash was recorded.
- **`brain.full_cns_artifact`:** optional schema-v3 config string (default `""`); `full-cns` loads a compiled CSR artifact directory via `load_compiled_artifact`; missing artifact raises `FileNotFoundError`; non-`full-cns` backends with a path raise `ConfigError`. Tests in `tests/test_brain.py` and `tests/test_config.py`; `docs/PARAMETERS.md` regenerated.
- **Docs:** `docs/GATE6_SCHEME.md` covering plugins, full CNS data, and artifact config.
- **Commercial/attribution:** `data.manifest.check_commercial`, `data/compile.py --commercial`, CC BY attribution header in compiled artifacts + README "Data attribution"; tests.
- **Native executable:** optional PyInstaller build (`scripts/build_native.py`, `scripts/smoke_native.py`, `make native`, `scripts/ff.py native`) produces `dist/native/fluidfly(.exe)`; verified Windows onefile and built/smoke-tested on Ubuntu/Windows/macOS in CI.
- **Native tracer kernel (Q4):** optional `native/fast_tracers.c` + `scripts/build_fast_tracers.py` + `plugins/native_tracers.py` (ctypes), bit-identical to pure Python; 13-17.5M tracer-steps/sec on repeated single-core runs (pure Python fallback ~122k/s). `tools/bench_tracers.py` exits 0 on the 1e6/s floor; CI `native-kernel` job builds, tests, and gates it. Build outputs are gitignored.
- **Benchmark:** `tools/bench_tracers.py` measures pure Python (~122k-135k/s) and the native kernel; Q4 1e6/s floor PASS with native kernel.
- **CI:** PR gate builds/runs zipapp; coverage, `native-binary` (Ubuntu/Windows/macOS), and `native-kernel` jobs added; core content/plugin identifier test.

### Changed

- Core cleanup: renamed generic `item(s)` locals/params to avoid content-identifier ambiguity (E2).
- `scripts/ff.py demo` now runs Gate 1/3/4/5 demos plus the Gate 6 plugin demo and prints metrics tables; `gate5`, `gate6`, `binary`, `native`, `native-kernel`, `coverage`, `bench` commands added.

## [0.5.0] - 2026-12-21 - Gate 5: ports and five adapters

### Added

- `ports/` renderer/input/clock/content-pack/storage protocols, conformance kit, and in-repo implementations.
- `adapters/` headless scenario runner, TUI, stdlib web dashboard (Re, nu, rendezvous, latency histogram, reward, event log, field canvas, replay scrubber), creature sim, and notebook Markdown adapter.
- `docs/ADAPTERS.md` fifth-adapter recipe, `tools/gate5_demo.py`, `tests/test_ports.py`, `tests/test_adapters.py`, `tests/test_game.py`.

## [0.4.0] - 2026-12-21 - Gate 4: replay, snapshots, metric sinks

### Added

- **Input tape**: `core/record/tape.py` canonical JSONL tape; `Engine(config, record_inputs=True)` records typed external inputs (`set_tau`, `ramp_tau`, `inject_force`, `deposit_scalar`) and `Engine(config, tape=...)` replays byte-identical event logs and state hashes.
- **Snapshots**: `core/record/snapshot.py` content-addressed `<sha256>.json`, format v2 with `state_hash`; v0/v1 migration with recorded diff; reload hash verification and exact continuation; tamper/future-version rejection.
- **Metrics**: `core/record/metrics.py` bounded non-blocking queue with drop counter and event-bus recorder; `ports/metric_sinks.py` null/memory/stdout/CSV/JSONL/optional Parquet sinks.
- **Engine**: `restore_state_dict`, `queue_input`, impulse force injection, scalar deposit command, mass-reference/scalar-last-sink state for exact continuation.
- **Tools/tests**: `tools/gate4_demo.py`; `tests/test_replay.py`, `test_snapshot.py`, `test_metrics.py`; total 140 tests.

### Changed

- Engine state hash now includes `mass_reference` for exact snapshot continuation; Gate 1 demo state hash prefix is `931cd3c64776d6e0` (log hash unchanged `250a6458...`).

## [0.3.0] - 2026-12-21 - Gate 3: agents, brain, coupling, scalar

### Added

- **Agents**: `core/agents/tracers.py` with periodic physical-domain advection/diffusion from the `agents` PCG64 stream, centroid/spread diagnostics, state round-trip.
- **Brain**: `core/brain/` CSR graph (fan-in normalization, degree-matched shuffle, uniform random, surrogate generator, compiled FlyWire artifact loader), deterministic LIF, `NeuralSubstrate` with four backends (`surrogate`, `shiu`, `full-cns` 15 ms decimation, `eon-bridge`), `SparseKC`, `CentralComplex`, `TDAgent` TD(lambda), `DescendingReadout`, optional non-biological plasticity off by default, `BrainClock` 240 Hz.
- **Coupling / scalar**: linear/saturating config-selectable bridges, `ForceAssembler` with counted clamps, `ScalarField` conservative advection-diffusion with delivery reward into TD.
- **Baselines**: four controllers (connectome, shuffled, random, equal-parameter MLP), benchmark table with LOSS markers, eon-bridge/shiu parity; `pr.yml` baselines job.
- **Engine**: optional closed-loop integration; all Gate 3 features disabled by default. Schema v3 with v2->v3 migration.
- **Tools/tests**: `tools/gate3_demo.py` (60 s closed loop), `tools/gate3_baselines.py`; `tests/test_agents.py`, `test_brain.py`, `test_coupling.py`, `test_baselines.py`, `test_docs.py`; total 125 tests.

### Changed

- Schema version bumped to 3; `params/fluidfly-1.0.json` and `docs/PARAMETERS.md` updated.
- Default Gate 1 determinism demo event-log SHA-256 changed to `250a6458...` because `run_start` records schema version 3.

## [0.2.0] - 2026-12-20 - Gate 2 gate + infrastructure

### Added

- **Gate 2 field layer**: D3Q19 BGK lattice-Boltzmann field with periodic streaming, optional Guo forcing, physical/lattice viscosity conversion, hard invariants (CFL, diffusion number, mass drift) raising typed errors, vorticity/Q-criterion diagnostics, local-maximum Q cores published as `rendezvous` events, 3D periodic Jacobi pressure sweeps with residual, bounded viscosity-degradation ramp with logged clamps, and `f=0` coast-to-dispersal survival.
- **Gate 2 tests**: D3Q19 model identities, viscosity formula, tau assertion, rest-field conservation, vortex mass conservation, forcing mass conservation, invariant violations, Q-core publication, pressure residual, viscosity ramp clamp logging, engine rest ticks.
- **Data plane**: `data/manifest.yaml` (6 verified FlyWire v783 files + 6 repos), stdlib-compatible manifest loader, verified resumable `data/fetch.py` with typed errors, deterministic `data/compile.py` (CSR float32 shards, fan-in normalization, 37.4x ratio on a 20k subset).
- **Cross-platform core-bundle puller**: `scripts/pull_core_bundle.py` plus PowerShell and POSIX wrappers; local core bundle pulled into `bundle/` (1.77 GB including Eon and Shiu repos).
- **Tooling**: `scripts/ff.py` cross-platform task runner, `scripts/size.py` storage ceilings, `scripts/clean_local.py`, `scripts/gen_params_doc.py`, `Makefile`.
- **Notebooks**: `00_compile.ipynb` (stream -> compile -> prune in Colab) and `10_baseline.ipynb` (gate run).
- **CI**: `pr.yml` surrogate-only gate, `nightly.yml` real-data job, `verify.yml` weekly manifest hash drift check (alongside the existing Python matrix `ci.yml`).
- **Docs**: README, ARCHITECTURE, DATA, COSTS, PROVENANCE, BENCH, CONTRIBUTING, SECURITY, NOTICE, LICENSE, gate report, work log, generated parameter reference.

### Changed

- Parameter reference is generated from `params/fluidfly-1.0.json` (schema v2) instead of a separate TOML file.

### Known limitations (honest)

- `core/brain`, `core/agents`, `core/coupling`, and `core/scalar` are documented empty packages; Gate 3 backends and tracers are not implemented.
- No replay tape, snapshots, TUI, web dashboard, or creature sim yet; Gates 4–5.
- Plugins and the four-controller baseline table are not implemented; Gate 6.
- Pure Python throughput is ~170 ticks/sec on the 6×6×6 rest-grid demo; the 1e6 tracer-steps/sec floor is a Gate 6 target and will need an optimized backend.
- Nightly workflow is verified green on GitHub Actions (run 50729542709) and uploaded `nightly-report.json` to the `nightly` release. Weekly `verify.yml` is authored; only its single-file streaming path has been exercised locally.

## [0.1.0] — 2026-12-20 — Gate 1 gate

### Added

- Pure Python `core/` package with module READMEs and `core/manifest.json` purity contract.
- Versioned config schema v2, strict validation, forward migration from v0/v1.
- Partitioned PCG64 RNG streams and deterministic Gaussian.
- Canonical event log (`fluidfly-eventlog-v1`) with SHA-256.
- Empty-grid determinism engine and `tools/gate1_demo.py`.
- AST purity gate, local CI, and Python matrix workflow.
