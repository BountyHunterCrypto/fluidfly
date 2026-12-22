<!-- SPDX-License-Identifier: CC0-1.0 -->
# GATE_STATUS.md — honest status against GATES.md

Last updated: 2026-12-22 (Gate 5 + Gate 6 complete except external A7/S11/Z2: plugins E1-E11, `full` profile pulled end to end with real MaleCNS/BANC 20k compiles, FlyWire v783 harmonized synapse Parquet + skeleton table verified in manifest on 2026-12-22 (13 manifest files), `brain.full_cns_artifact`, coverage 91.97%/88.47%, zipapp + native executables, release `v0.6.3`, Q4 native kernel, L3/L5, S6, P9, Q2, Q5, S10, Z5, Z6; 199 tests).
Status vocabulary: **PASS** (test or observed CI run exists and is green),
**PARTIAL** (some evidence, gate not fully met), **TODO** (not built),
**BLOCKED** (needs external action).

| Gate | Status | Evidence / gap |
| --- | --- | --- |
| G0.1 repo public, Actions enabled, branch protection | PASS | Public repo `BountyHunterCrypto/fluidfly`, Actions enabled; `main` protected with strict required checks: `surrogate-only gate`, `coverage floors`, `native tracer kernel (Q4 floor)`, `native binary (ubuntu-latest)`, `native binary (windows-latest)`, `native binary (macos-latest)`, `shuffled-wiring A/B (surrogate-only)`, plus linear history and no force pushes/deletions (`gh api .../protection` verified). Vulnerability alerts and Dependabot automated security fixes are enabled. Admin direct pushes still bypass required checks (`enforce_admins=false`). Gate 3 `eb9a7bd`, Gate 4 `b09a201`, Gate 5 `6634191`, Gate 6 hardening `9f044b2`, manifest fix `49c8abf`, native workarounds `1c2ac28`: `pr` (all 7 jobs) and `ci` 3x3 matrix green. |
| G0.2 `make` clean checkout -> binary, no network | PASS (with build-tool note) | `make binary` builds `dist/fluidfly.pyz` offline with stdlib zipapp; `make native` / `scripts/build_native.py` builds a native standalone executable with PyInstaller (optional build tool: `pip install pyinstaller`; verified Windows local `fluidfly.exe` ~161 MB latest build (161,538,029 bytes, sha256 `4c4f83c6...ab92c3405`) runs `version` 0.6.3 + `demo`; CI `native-binary` job builds/smoke-tests Ubuntu/Windows/macOS). On a machine without PyInstaller, offline `make` produces the zipapp, which requires a Python runtime. |
| G0.3 `make size` ceilings green, <200 MB | PASS | `scripts/size.py` (also `make size` / `scripts/ff.py size`): SIZE PASS; tracked files ~0.9 MB, largest ~36 KB, no LFS. |
| G0.4 surrogate backend zero downloads | PASS | `SurrogateSubstrate`/`surrogate_graph` used by all PR tests; no network access in test/CI path. |
| G0.5 LICENSE, NOTICE, PROVENANCE, CONTRIBUTING, SECURITY | PASS | All present at repo root (`test_docs.py`). |
| L1 every manifest entry has url, license, sha256, retrieval date | PASS | `data/manifest.yaml`: every file/repo entry has `url`, `license`, `sha256` (files), per-entry `retrieved` (YYYY-MM-DD) enforced by `tests/test_manifest.py::test_validation_requires_retrieval_date`. |
| L2 v630/v783 license verified as fetched, recorded true one | PARTIAL | FlyWire v783 files are recorded CC-BY-4.0 with URLs and SHA-256; no v630 entry exists in the manifest. No license is invented. |
| L3 no GPL source compiled; CI asserts boundary | PASS | Eon `fly-brain` (GPL-2.0-or-later) is cloned only into gitignored `bundle/` for optional subprocess use, never linked into core or packaged into executables; core purity gate asserts core imports, and `tests/test_binary.py` asserts the zipapp contains only original FLUIDFLY packages (`core`, `ports`, `adapters`, `plugins`, `params`, CLI) and never `bundle`, `repos`, or `native` scratch. |
| L4 `--commercial` refuses CC BY-NC entries | PASS | `data.manifest.check_commercial` + `data/compile.py --commercial`; `tests/test_manifest.py::test_commercial_filter_refuses_noncommercial_entries`, `tests/test_compile.py::test_commercial_flag_refuses_noncommercial_manifest`. |
| L5 CC BY attribution in README and exported artifact headers | PASS | README "Data attribution" section; `run_start` event includes `attribution`; snapshot v2 wrapper includes `attribution`; metric sinks emit attribution header/comment/metadata (stdout, CSV, JSONL, Parquet); compiled `artifact.json` and shard `meta.json` include attribution. `tests/test_docs.py::test_attribution_header_on_event_log_snapshot_metrics`, `test_metrics.py`, `test_snapshot.py`. |
| L6 no franchise name in identifiers | PASS | No franchise identifiers in repo; generic terms only. |
| L7 no decompiled binary / scraped art or audio | PASS | Repo contains original source/text only; no binaries or art assets. |
| L8 no telemetry, no key required, no phone-home | PASS | Core forbids network imports; no telemetry or keys in tree; data scripts fetch only manifest URLs. |
| P1 tau > 0.5 at config load; negative viscosity impossible | PASS | `test_tau_must_exceed_half`, `test_tau_must_lie_inside_viscosity_ramp`, `test_tau_assertion`. |
| P2 CFL <= 1 every tick, typed error | PASS | `test_cfl_violation_raises_every_tick_check`, `test_helper_boundaries`. |
| P3 diffusion number <= 1/6 every tick | PASS | `test_diffusion_number_violation_raises_on_step`, config tests. |
| P4 mass drift under tolerance over 10k ticks | PASS | `test_ten_thousand_tick_coast_conserves_mass_and_disperses` (10,000 ticks, drift < 1e-9). |
| P5 Jacobi residual per tick, monotone across sweeps | PASS | `test_pressure_residual_and_q_cores_published`, `test_jacobi_residual_monotone_across_sweeps`. |
| P6 Q cores on bus; threshold configurable | PASS | `test_pressure_residual_and_q_cores_published`, `test_no_cores_above_high_threshold`; threshold from config. |
| P7 f=0 coasts to dispersal, alive 10k ticks | PASS | `test_ten_thousand_tick_coast_conserves_mass_and_disperses`. |
| P8 viscosity ramp traverses min to max without divergence | PASS | `test_viscosity_ramp_traverses_full_range_without_divergence`. |
| P9 degradation graceful: latency rises, function persists | PASS | `tools/bench_degradation.py`: tracer latency to 0.2 m in a decaying vortex 7/8/9/16 ticks for tau 0.51/0.55/0.62/0.80 (non-decreasing; start cell off the stagnation point for cross-platform stability); tau 2.0 run alive and mass-conserving; `tests/test_degradation.py`. |
| B1 NeuralSubstrate trait, four backends | PASS | `tests/test_brain.py::test_four_backends_conform_to_neural_substrate`; surrogate, shiu, full-cns, eon-bridge. |
| B2 per-neuron fan-in normalization at load, parameterized | PASS | `CSRGraph.normalize_fan_in`, `brain.fan_in_normalization`; `test_surrogate_normalization_and_fan_in`. |
| B3 fan-in A/B normalized beats raw; raw saturates | PASS | `test_fan_in_normalization_beats_raw_and_raw_saturates`. |
| B4 caveat list verbatim in every backend README | PASS | `test_caveat_list_verbatim_in_every_backend_readme`. |
| B5 no document calls output an upload | PASS | `test_no_document_calls_output_an_upload`. |
| B6 tiered deployment full/subsampled/surrogate, cross-tier consistency | PASS | `test_cross_tier_consistency` (shiu vs full-cns rate correlation > 0.8; surrogate active). |
| B7 full-cns 10-20k subsample, 15 ms decimation | PASS | `test_full_cns_decimation_and_20k_subsample` (20k neurons, 2 updates in 10 brain steps); `brain.full_cns_artifact` loads a compiled CSR artifact from config (`test_engine_full_cns_loads_artifact_from_config`); artifact loader test when bundle present. |
| B8 plasticity off by default, marked non-biological | PASS | `test_plasticity_off_by_default_and_non_biological`; params default false; README says non-biological. |
| B9 brain clock decoupled, 240 Hz under jitter | PASS | `test_240_hz_uniform_and_jittered`; closed-loop demo 14,400 brain steps in 60 s. |
| R1 four controllers: connectome, shuffle, random, equal-param MLP | PASS | `core/brain/baselines.py`, `test_four_controllers_and_equal_parameter_mlp`. |
| R2 every benchmark table reports all four columns | PASS | `format_benchmark_table`, `test_table_reports_all_four_and_marks_losses`. |
| R3 connectome loss rows marked in the table | PASS | `connectome_loss` and `LOSS` marker; synthetic-loss test. |
| R4 shuffled-wiring A/B is a CI job | PASS | `tools/gate3_baselines.py`; `pr.yml` `baselines` job; `test_shuffled_wiring_ab_is_reproducible_and_runs`. |
| R5 eon-bridge vs shiu parity correlation above threshold | PASS | `parity_check` correlation 0.9906 (> 0.8) in `tests/test_baselines.py`/`test_brain.py` and gate3 baselines job. |
| X1 sensory state -> neuron drive documented/parameterized | PASS | `core/coupling/README.md`, `BrainController._drive`, `brain.drive_gain`, bridge mapping; `tests/test_coupling.py`. |
| X2 descending readout -> body force documented/parameterized | PASS | `core/coupling/forces.py` equation + `coupling.alpha/beta/gamma/force_scale/max_force`; `ForceAssemblerTests`. |
| X3 bridge swappable by config, two implementations | PASS | `coupling.bridge` linear/saturating; `test_two_bridges_are_swappable_and_parameterized`, `test_engine_selects_bridge_from_config`. |
| X4 closed loop runs 60 s without divergence | PASS | `test_closed_loop_runs_60_seconds_without_divergence` (1200 ticks, CFL <= 1, mass drift < 1e-9); `tools/gate3_demo.py`. |
| X5 removing brain collapses behavior to stated baseline | PASS | `test_removing_brain_collapses_to_passive_baseline` (passive baseline KE = 0, no actuator; brain run active). |
| D1 partitioned RNG streams | PASS | `test_streams_are_partitioned`, locked vectors. |
| D2 twin run byte-identical event log | PASS | `test_two_runs_seed_42_identical_event_log_and_state`, `tools/gate1_demo.py`. |
| D3 input tape round-trip | PASS | `tests/test_replay.py` (recorded tape with force/tau/scalar inputs replays byte-identical event log and state hash); `tools/gate4_demo.py`. |
| D4 no wall-clock reachable from sim logic | PASS | Purity gate forbids `time`/`datetime`/`threading` in core; `test_repository_core_is_pure`. |
| D5 snapshots content-addressed and versioned | PASS | `SnapshotStore` (`<sha256>.json`, format v2); `test_content_addressed_write_reload_and_continuation`. |
| D6 snapshot reload hash matches | PASS | `load_into` verifies recorded `state_hash`; continuation state hash equal after 10 ticks. |
| D7 N-to-N+1 snapshot migration recorded diff | PASS | `migrate_snapshot` v0->v1->v2 and v1->v2 with diff steps; `test_v0_and_v1_migration_recorded_diff`. |
| D8 nondeterminism sources listed with pins | PASS | `DETERMINISM.md`. |
| S1 no committed file > 5 MB; LFS < 900 MB | PASS | `scripts/size.py`; `tests/test_tools.py::test_size_report_passes`. |
| S2 raw source tables never stored | PASS | Raw files are `tier: stream` in `data/manifest.yaml`; `bundle/` is gitignored and pruned by `scripts/clean_local.py`; repo contains no raw tables. |
| S3 fetch hash-verifies, resumes, retries with backoff | PASS | `data/fetch.py`; `tests/test_fetch.py` (local fixture tests); bundle pull verified cached 0-byte re-run. |
| S4 compile beats 20x input/output ratio | PASS | 20k shard: 104,270,629 -> 2,787,075 bytes (37.41x), recorded in `BENCH.md`/`docs/GATE_REPORT.md`. |
| S5 compile deterministic | PASS | Repeat compile produced identical `artifact.json` SHA-256 `1f7053dc...`; `tests/test_compile.py`. |
| S6 kill mid-compile; resume without re-streaming | PASS | `data/compile.py --resume` reuses valid existing shards (verifying manifest hash, compile config, file sizes and SHA-256s) and streams only missing shards; `tests/test_compile.py::test_resume_reuses_valid_shard_without_re_streaming` proves shard 0 is reused, only shard 1 is read, and the resumed artifact is byte-identical to a fresh compile. |
| S7 `make clean-local` tree <200 MB | PASS | `scripts/clean_local.py` exists and is wired to `make clean-local`; size ceiling test passes. |
| S8 PR jobs surrogate-only, zero downloads, <8 min | PASS | GitHub `pr` run 50729435201 succeeded in 22 s; workflow downloads no data. |
| S9 nightly completes end to end, no manual step | PASS | GitHub `nightly` run 50729542709 succeeded (7m26s) and uploaded `nightly-report.json` to release `nightly`. |
| S10 weekly hash re-verification opens issue on drift | PASS | `.github/workflows/verify.yml` observed green on 5 consecutive `workflow_dispatch` runs on `main` at `edc92ef` (50924475152, 50924479462, 50924483816, 50924487318, 50924491461); drift issue step runs only when `fetch.py` exits 2 (integrity), transport failures (exit 3) annotate without opening an issue; `tests/test_fetch.py::test_cli_exit_codes_distinguish_drift_from_transport` verifies exit codes 2 vs 3. |
| S11 no credential in tree; service account scoped | PARTIAL | No credentials in tree; `.gitignore` excludes keys. No service account exists yet to scope to one folder. |
| A1 port conformance kit passes for every adapter | PASS | `ports/conformance.py` `check_*`; `tests/test_ports.py` covers Null/Text/Canvas/Markdown renderers, Null/Scripted/Tape inputs, Fixed/Stepping clocks, Static/Memory content packs, Memory/File storage, metric sinks; `tools/gate5_demo.py`. |
| A2 null, text, canvas renderers conform | PASS | `NullRenderer`, `TextRenderer`, `CanvasRenderer` in `ports/renderer.py`; `test_null_text_canvas_and_markdown_renderers_conform`. |
| A5 all four adapters launch from config, no rebuild | PASS | `python -m adapters <headless\|tui\|web\|game\|notebook>`; `tests/test_adapters.py`; `tools/gate5_demo.py` launches all five from `params/fluidfly-1.0.json`. |
| A7 fifth adapter addable from docs alone | PARTIAL | `docs/ADAPTERS.md` + worked fifth adapter `adapters/notebook` + conformance test; independent external reader verification not yet performed. |
| A6 metric sink blocks without stalling sim; drops counted | PASS | `BoundedMetricQueue`/`MetricRecorder` (`core/record/metrics.py`), `tests/test_metrics.py`; sim never calls sink in a tick, drops counted. |
| A3 core purity grep fails build on UI import | PASS | `tools/check_core_purity.py`, `tests/test_purity.py`, CI `pr.yml`/`ci.yml`. |
| A4 no renderer call inside a tick | PASS | Engine has no renderer/ports imports (purity); no display call exists in tick path. |
| E1 core boots with plugins absent | PASS | `plugins/` is optional; core AST has no plugin/content imports (`tests/test_docs.py`), `tools/gate6_plugins_demo.py` scans core imports, and all Engine tests boot without importing plugins. |
| E2 no dinosaur/item/gene identifier in core | PASS | Core AST content-identifier scan in `tests/test_docs.py`; core contains no content identifiers. |
| E3 named faucets/sinks and anti-idle-farm rules | PASS | `plugins/economy.py` (`FAUCETS`, `SINKS`, `AntiIdleFarm`, `CurrencyLedger`) and adapter `ECONOMY_FAUCETS`/`anti_idle_factor`; `tests/test_plugins.py::EconomyTests`, `test_economy_faucets_sinks_and_anti_idle_rule`. |
| E4 every item is a force term with wire format and overlap rule | PASS | `plugins/items.py` 40-item `ITEM_CATALOG`, `fluidfly-item-v1` `to_wire`, `overlap_force_terms` (`additive`/`max`/`replace`); `ItemTests`; adapter `MarketItem.wire_format`/`apply_overlap`. |
| E5 plasticity cost scales with delta, not level | PASS | `plugins/genetics.py::plasticity_cost`/`plasticity_step`; `GeneticsTests::test_plasticity_cost_scales_with_delta_not_level`; adapter `apply_plasticity`. |
| E6 carrying capacity enforced without hard cap | PASS | `plugins/reproduction.py::CarryingCapacity` logistic + positive floor; `ReproductionExtinctionTests`; adapter `birth_probability(n)`. |
| E7 five power tracks each with hard counter | PASS | `plugins/power.py` `POWER_TRACKS`/`HARD_COUNTERS`/`PowerSystem`; `PowerTests`; adapter `POWER_TRACKS`/`counter_pressure`. |
| E8 exploration driven by novelty signal | PASS | `plugins/exploration.py::NoveltyExplorer` visit-count novelty + weighted neighbor choice, no waypoints; `ExplorationTests`; adapter `SparseKC`-based `_candidate_novelty`. |
| E9 item pickup edits genome, not inventory count | PASS | `plugins/items.py::apply_item_to_genome` and `Market.buy` edit one gene; no inventory field; `ItemTests::test_item_pickup_edits_genome_no_inventory`; adapter `Market.buy`. |
| E10 any random valid genome round-trips | PASS | 100 random `Genome` round-trips + mutation bounds + 10 pleiotropic traits in `GeneticsTests`; adapter genome round-trip test. |
| E11 extinction/refugia/clade-at-zero defined | PASS | `plugins/reproduction.py::Refugia`/`ExtinctionManager` (zero marks extinct; only refugia reseed; no resurrection); `ReproductionExtinctionTests`; adapter `reseed_from_refugia`. |
| Q1 coverage 80% core / 60% overall | PASS | `tools/coverage_check.py` (coverage.py, 199 tests) -> core 91.97% (2737/2976), overall 88.47% (4290/4849); CI `coverage` job in `pr.yml`. |
| Q2 public types documented; module READMEs | PASS | `tools/check_docstrings.py` audits module docstrings, top-level public classes/functions across `core/ports/plugins/adapters`, public methods of public core classes, and README.md contracts for every package directory; wired into `scripts/ff.py test`, PR gate, and `tests/test_tools.py`. All public core/ports/plugins/adapters symbols now documented. |
| Q3 parameter reference generated from schema | PASS | `scripts/gen_params_doc.py` -> `docs/PARAMETERS.md`; `scripts/ff.py test` checks `--check`; `tests/test_tools.py`. |
| Q4 perf floor 1e6 tracer-steps/sec, BENCH.md | PASS (native kernel) | Pure Python core: ~121,841-126,400 tracer-steps/sec (fallback). Optional native kernel (`native/fast_tracers.c`, built with zig cc/gcc/clang, loaded via `plugins/native_tracers.py` ctypes; bit-identical to Python reference): **13-17.5M tracer-steps/sec** on repeated single-core runs (initial run 5.77M/s under load; 10,000 tracers x 200 ticks). `tools/bench_tracers.py` exits 0; CI `native-kernel` job installs ziglang, builds, tests bit-identical, runs floor. |
| Q5 six workflows green on main 5 consecutive runs | PASS | Six workflows (`ci`, `pr`, `nightly`, `verify`, `docs`, `release`); `python tools/workflow_audit.py` exits 0 with last-5 completed main runs all `success` for every workflow. Evidence: `ci` 3x3 matrix + `pr` all jobs (rerun macOS runner cancellations), `nightly` x5 on `edc92ef` (50924495590, 50924499677, 50924503857, 50924508397, 50924512373), `verify` x5 on `edc92ef` (50924475152, 50924479462, 50924483816, 50924487318, 50924491461), `docs` 10 consecutive, `release` main builds + 4 dispatches after `828b2d7`. `release.yml` builds Ubuntu/Windows on main and macOS on release tags (scarce macOS hosted runners were being cancelled). |
| Z1 `make demo` headless metrics table | PASS | `make demo` / `scripts/ff.py demo` runs Gate 1, 3, 4, 5 headless demos and prints metrics tables; verified locally via `scripts/ff.py demo`. |
| Z2 60-second quickstart clean machine fresh reader | PARTIAL | Clean-clone verification on 2026-12-21 (temp dir, `git clone --depth 1` at `d2c7171`, Python 3.15.2): `scripts/ff.py test` exit 0, zipapp build + `version`/`demo` exit 0, headless/notebook/game adapters exit 0. Independent fresh-reader human sign-off still pending. |
| Z3 README states what this is not | PASS | README "What this is not" section (not a mind upload, not a validated emulation, connectome-constrained); `tests/test_docs.py`. |
| Z4 COSTS.md free-tier limits | PASS | `COSTS.md` present and covers Colab/Kaggle/Drive/Actions/LFS limits. |
| Z5 Mac/Linux installers smoke/experimental | PASS (marked experimental) | README "Platform and binary notes" marks macOS/Linux packaged installers (MSI/PKG/DEB) as **experimental** and not shipped; supported paths are source, offline zipapp, PyInstaller executable (built/smoke-tested on Ubuntu/macOS in CI `native-binary` and published by `release.yml`), and adapters. |
| Z6 CHANGELOG since last tag | PASS | `CHANGELOG.md` covers 0.1.0 through 0.6.3 with sections ordered newest-first; annotated tag `v0.6.3` pushed and GitHub release published (`release.yml` run 50915495336 success) with assets `fluidfly-v0.6.3.pyz` (134,981 bytes), `fluidfly-linux-x86_64` (22,558,792 bytes), `fluidfly-macos` (8,141,104 bytes), `fluidfly-windows-x86_64.exe` (9,187,627 bytes). |

## Gate 3 summary

Gate 3 shipped: `core/agents` (tracers), `core/brain` (CSR graph, LIF,
four backends, sparse KC, heading, TD(λ), plasticity, baselines),
`core/coupling` (swappable bridges, force assembler), `core/scalar`
(advection-diffusion), and engine closed-loop integration behind schema v3
config (all Gate 3 features disabled by default, so Gate 1/2 behavior is
unchanged). Tests: 125 total. `tools/gate3_demo.py` runs 60 s closed loop
(1200 ticks, 14,400 brain steps, CFL 0.457); `tools/gate3_baselines.py` prints
the four-controller table and parity 0.9906.

## Gate 4 summary

Gate 4 shipped: `core/record/tape.py` (canonical input tape, record/replay),
`core/record/snapshot.py` (content-addressed v2 snapshots, v0/v1 migration,
reload hash verification), `core/record/metrics.py` (bounded non-blocking queue,
drop counter, event-bus recorder), `ports/metric_sinks.py` (null, memory,
stdout, CSV, JSONL, optional Parquet). Engine supports `record_inputs=True`,
replay via `Engine(config, tape=...)`, `queue_input`, and `restore_state_dict`.
Tests: `test_replay.py`, `test_snapshot.py`, `test_metrics.py`; total 140 tests.

## Gate 5 summary

Gate 5 shipped: `ports/` renderer/input/clock/content_pack/storage/conformance
plus existing metric sinks; adapters `adapters/headless` (scenario runner,
tape replay, snapshot, exit codes), `adapters/tui` (ASCII heatmap + log pane),
`adapters/web` (stdlib HTTP dashboard with Re, nu, rendezvous rate, latency
histogram, reward signal, live log, field canvas, replay scrubber), `adapters/game`
(40-gene genomes, bodies, metabolism, market, terrain exploration, plasticity
cost proportional to delta), and `adapters/notebook` (fifth adapter / Markdown).
Launcher `python -m adapters <name>` and docs/ADAPTERS.md. Tests:
`test_ports.py`, `test_adapters.py`, `test_game.py`; total 159 tests.

## Gate 6 summary

Shipped: optional `plugins/` layer (genetics, items, economy, power,
reproduction, exploration) with 14 plugin tests and `tools/gate6_plugins_demo.py`
(E1-E11); adapter-side E3-E11 contracts in `adapters/game/creature_sim.py` + 13
game tests; `full`-profile manifest entries with verified SHA-256/size/
CC-BY-4.0/per-entry retrieval dates for MaleCNS v1.0 (weights, annotations,
neurotransmitters) and BANC v888 (meta, v3 edgelist) - FlyWire v783
synapse/skeleton tables remain pending verified hashes (network throttled);
`brain.full_cns_artifact` config loading of compiled CSR artifacts
(`test_engine_full_cns_loads_artifact_from_config`); offline zipapp binary
(`scripts/build_binary.py`, `fluidfly_cli.py`, `make binary`, `make all`);
native standalone executable via PyInstaller (`scripts/build_native.py`,
`make native`, `scripts/smoke_native.py`; Windows onefile verified locally and
CI `native-binary` matrix Ubuntu/Windows/macOS); native tracer kernel
(`native/fast_tracers.c`, `scripts/build_fast_tracers.py`, `plugins/native_tracers.py`,
bit-identical to pure Python, **13-17.5M tracer-steps/sec** latest repeated
runs vs pure-Python ~122k/s; CI `native-kernel` job + `tools/bench_tracers.py`
Q4 floor PASS);
coverage gate (`tools/coverage_check.py`, CI `coverage` job);
`--commercial` license filter (`data/manifest.py`, `data/compile.py`);
CC BY attribution in README and compiled artifact headers; core content-identifier
cleanup/test; MaleCNS v1.0 (`arrow-malecns`) and BANC v888 (`arrow-banc`) compile
adapters; real BANC v888 compile verified (`--subset 20000`: 20,000 neurons,
125,750 nnz, 1,247,392 bytes, 334.07x ratio, deterministic artifact SHA-256
`6f0c8d8e...`, loads into `full-cns`); real MaleCNS v1.0 compile verified
(`--subset 20000`: 20,000 neurons, 2,549,551 nnz, 20,637,810 bytes, 51.64x,
artifact SHA-256 `15e0d4da...`, loads into `full-cns`); `full` profile pulled
end to end (all 11 manifest files then listed cached + SHA-256 verified; FlyWire
v783 harmonized synapse Parquet and skeleton table verified and added 2026-12-22,
13 manifest files total); Q2 docstring/README
audit + generated `docs/API_REFERENCE.md`; `docs.yml` + `release.yml` workflows;
tag `v0.6.3` with published release assets; 199 tests (coverage.py: core 91.97%,
overall 88.47%).
`docs/GATE6_SCHEME.md` documents items 1-2.

## Still open / blocked (explicit)

1. **A7 independent fifth-adapter verification:** needs a person who has not
   read core source to follow `docs/ADAPTERS.md` and sign off.
2. **Remaining full CNS tables (optional completeness):** the FlyWire v783
   harmonized synapse Parquet (`fafb_783_synapses.parquet`, 2.04 GB) and
   skeleton table (`sk_lod1_783_healed_ds2.parquet`, 5.36 GB) are verified in
   the manifest (2026-12-22) but not yet compiled. Still unlisted (no complete
   verified SHA-256 stream): canonical raw Zenodo `flywire_synapses_783.feather`
   (9.49 GB), MaleCNS `syn-points` (13.06 GB), and BANC v888
   `synapses_v3_enriched.parquet` (19.73 GB). MaleCNS v1.0 and BANC v888 compile
   adapters are written and tested; the `full` profile was pulled end to end for
   the 11 files then listed (all cached and SHA-256-verified), and real
   20k-neuron BANC (125,750 nnz, 334.07x) and MaleCNS (2,549,551 nnz, 51.64x)
   shards compiled deterministically and loaded into `full-cns`.
3. **S11 service-account scoping, Z2 independent fresh-reader sign-off:** the
   only remaining checklist items besides A7 (S10, Q5, Z5, Z6, Q2, S6, P9 are
   done; see `docs/SIGN_OFFS.md`).
4. **Native build tools are optional dependencies:** PyInstaller for native exe
   and ziglang/gcc/clang for the native tracer kernel; both are wired into CI
   jobs, never core dependencies. On a machine without them, offline `make`
   still builds the zipapp and pure-Python core runs at ~122k tracer-steps/s.
