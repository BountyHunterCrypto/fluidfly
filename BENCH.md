# BENCH.md

Benchmark log. Numbers are measured on the development workstation (Windows, Python 3.15.2, pure Python) unless stated. Re-measure on CI hardware before comparing.

## Gate 5 baseline (2026-12-21)

| Measurement | Result | Notes |
|---|---|---|
| Unit suite | 159 tests pass in ~46 s | Includes Gate 5 port/adapters/creature-sim tests. |
| `tools/gate5_demo.py` | GATE 5 OK | Ports conformance + all five adapters from `params/fluidfly-1.0.json`; headless log 1804 bytes; TUI 2 screens/1675 chars; web html 4076 chars, tick 6, Re=0.324, nu=8.000e-01, 14 events; creature sim population 5, births 7, deaths 8, explored 0.390, trades 5; notebook 662 chars. |
| Web dashboard latency | per-tick adapter latency recorded in histogram | Wall-clock measured only in the adapter; core has no wall-clock import. |
| Core purity | OK, 32 files scanned, zero forbidden imports | `tools/check_core_purity.py`. |

## Gate 2 baseline (2026-12-20)

| Measurement | Result | Notes |
|---|---|---|
| Unit suite (`python -m unittest discover -s tests`) | 70 tests pass in ~17 s | Core tests + data-plane tests. |
| Gate 1 determinism demo (`tools/gate1_demo.py`) | 1000 ticks, 1101 events, 162,471 event bytes | Seed 42, 6×6×6 rest LBM grid; event-log SHA-256 `22f56e425b7d032a1128d3b4d2aa01a4067adb300705d4e1d5f5ebf79565297d`; state SHA-256 prefix `931cd3c64776d6e0`; twin run byte-identical. |
| Demo timing | run a 5.54 s, run b 5.88 s; ~170 ticks/sec | Pure Python, interpreted, single process. |
| Compile `--subset 20000` (FlyWire v783 Parquet) | 318,232 nnz, 2,787,075 bytes, 37.41x input/output | Input 104,270,629 bytes; artifact.json SHA-256 `1f7053dcb0ee33b9043747150c98d4b024fa1bdfee651157f0ad79d4b6064995`; repeat run byte-identical. |
| Core bundle pull (`core`) | 1,765,616,707 bytes including repos; 48.7 s | 6 files (992,454,716 bytes) + 2 repo clones; 0 bytes downloaded on re-run because cache verified. |
| Repo size | ~6 MB tracked before docs; well under 200 MB | See `python scripts/size.py` for current numbers. |
| Core purity | OK, 18 files scanned, zero forbidden imports | AST scan + `core/manifest.json`. |

## Gate 3 baseline (2026-12-21)

| Measurement | Result | Notes |
|---|---|---|
| Unit suite | 125 tests pass in ~35 s | Includes Gate 3 agents/brain/coupling/scalar/baselines and 10k-tick field test. |
| Gate 3 closed-loop demo (`tools/gate3_demo.py`) | 1200 ticks = 60 s sim, 14,400 brain steps, CFL 0.457, mass drift 2.1e-11 | 6x6x6 grid, 8 tracers, 32-neuron surrogate, linear bridge, force clamp 0.00025; ~11 s wall. |
| Gate 1 determinism demo | 1000 ticks, 1101 events, 162,471 bytes; log SHA-256 `20039a37...`; ~219 ticks/s | Current schema v3 run_start; state SHA-256 prefix `931cd3c64776d6e0`. |
| Four-controller benchmark (`tools/gate3_baselines.py`) | seed 123: connectome 0.3333, shuffled 0.3333, random 0.3333, MLP 0.2500 (n=48, nnz=268); seed 321: 0.1667 / 0.1667 / 0.1667 / 0.0000 | Scores are target-group spike fraction; ties are not marked LOSS. |
| eon-bridge vs shiu parity | Pearson r = 0.9906 (80 vs 84 spikes over 30 steps) | Identical CSR graph and input drive. |
| Full-CNS 20k synthetic subsample | 20,000 neurons, 39,865 edges, 15 ms decimation, 2 network updates in 10 brain steps, ~0.04 s | No downloads; compiled FlyWire artifact loader verified locally when bundle present. |
| Fan-in A/B | raw (fan-in sum ~100) saturates: max rate ~228 Hz, 46/48 active; normalized wins localized-response score | Fixed 4-neuron stimulus, 40 steps. |

## Gate 4 baseline (2026-12-21)

| Measurement | Result | Notes |
|---|---|---|
| Unit suite | 140 tests pass in ~37 s | Adds replay, snapshot, and metric-sink tests. |
| Gate 4 demo (`tools/gate4_demo.py`) | 3 tape entries; replay identical; reload hash match; continuation match | Tape SHA-256 `03a591b4...`; snapshot address `d06966dd...`. |
| Snapshot format | v2 content-addressed; v0/v1 migration diffs recorded | Reload verifies state hash; 10-tick continuation state hash equal. |
| Metric queue | capacity 4, 20 ticks without consumer -> drops counted; sim unaffected | Sink never called inside a tick. |

## Gate 5/6 hardening baseline (2026-12-21)

| Measurement | Result | Notes |
|---|---|---|
| Unit suite | 198 tests pass in ~40 s | Includes ports/adapters/game/economy/binary tests. |
| Coverage (`tools/coverage_check.py`, coverage.py) | core 91.97% (2737/2976), overall 88.47% (4290/4849) | Floors 80% / 60% PASS; CI `coverage` job added. |
| Gate 5 demo (`tools/gate5_demo.py`) | all five adapters launch from config; ports conform | Headless log, TUI screens, web HTML/JSON, creature sim, notebook Markdown. |
| Offline binary | `dist/fluidfly.pyz` builds and runs `version`/`demo --ticks 5` | Stdlib zipapp; requires Python runtime (not native). |
| Tracer throughput, pure Python (`tools/bench_tracers.py`) | ~121,841-134,584 tracer-steps/sec single core (1000 tracers x 50 ticks, Windows 11, Python 3.15.2) | Reference fallback; below 1e6 floor. |
| Tracer throughput, native kernel (`native/fast_tracers.c` via ctypes) | **13-17.5M tracer-steps/sec** on repeated single-core runs (latest 13,067,113/s; 10,000 tracers x 200 ticks in 0.114 s; initial run 5,770,835/s under load) | Bit-identical to pure Python reference; Q4 floor 1,000,000 **PASS**. Built with zig cc (`pip install ziglang`) or gcc/clang. |
| Native executable (PyInstaller 6.22.3) | `dist/native/fluidfly.exe` ~161 MB latest build (161,538,029 bytes, sha256 `4c4f83c6...ab92c3405`; earlier builds 161,357,983, 161,356,244, 161,355,548, and 159,203,072 bytes); runs `version` 0.6.3 and `demo --ticks 5` | Verified locally on Windows; CI `native-binary` builds on Ubuntu/Windows/macOS. |
| Commercial filter | `--commercial` refuses CC-BY-NC manifest; passes current CC-BY/MIT manifest | `test_commercial_filter...`, `test_commercial_flag...`. |
| Creature sim E-track | faucets/sinks, anti-idle, item wire format/overlap, 5 power tracks + counters, soft capacity, novelty exploration, genome edits, refugia/extinction | `tests/test_game.py` 13 tests. |
| Real BANC v888 compile (`arrow-banc`, `--subset 20000`) | 20,000 neurons, 125,750 nnz, output 1,247,392 bytes, input 416,712,388 bytes, ratio **334.07x**, compile 2.99 s (warm page cache), repeat run byte-identical | Artifact SHA-256 `6f0c8d8e57e85b21dbe1a7371e5c96f95099f3672f7201ab3225c937cb7da2a2`; loads as `CSRGraph` (state hash prefix `d9fe8b9077482b41`) and runs in `full-cns` (5 decimated updates in 20 brain steps, 384 spikes). Source files SHA-256-verified against manifest (`banc_v888_meta` 57,550,730 bytes, `banc_v888_edgelist_v3` 359,161,658 bytes). |
| Real MaleCNS v1.0 compile (`arrow-malecns`, `--subset 20000`) | 20,000 neurons, **2,549,551 nnz**, output 20,637,810 bytes, input 1,065,725,260 bytes, ratio **51.64x** (above 20x gate), compile 15.98 s cold / 26.29 s repeat, repeat run byte-identical | Artifact SHA-256 `15e0d4dabb6c9805364acdc217cec35f6367e946a46faddbb99275c92036005d`; loads as `CSRGraph` (state hash prefix `e394672240b19b81`) and runs in `full-cns` (5 decimated updates in 20 brain steps, 384 spikes). Source files SHA-256-verified against manifest (weights 1,051,241,946 bytes, annotations 14,483,314 bytes, neurotransmitters 43,282,834 bytes). |
| Full profile fetch | All 10 manifest files cached + SHA-256 verified (`fetch.py --profile full`), plus 2 repo clones | Files: FlyWire v783 (6) + MaleCNS v1.0 (3) + BANC v888 (2). Weights fetched via 16-thread HTTP Range chunks (~0.56 MB/s aggregate vs ~35 KB/s single stream) and full-file SHA-256 verified. |
| Real MaleCNS/BANC schema probe | HTTP Range reads of remote Arrow IPC footers/batches | MaleCNS weights: `body_pre:int64, body_post:int64, weight:int64`, 2,318 batches x 65,536 rows. MaleCNS annotations: `bodyId:int64` (211,577 rows). BANC meta: 3 batches, 188,508 unique `banc_888_id` strings. BANC edgelist: `pre:string, post:string, count:int32, norm:double, post_count:int32, pre_count:int32`, 208 batches x 65,536 rows. |

## Gate 6 Q4 target and measurement method

The project brief sets a performance floor of **1,000,000 tracer-steps per second on a single core**, recorded here and not regressed. Measured with:

```text
tracer_steps_per_second = (n_agents * n_ticks) / elapsed_seconds
```

Status: **PASS with the optional native kernel** (`native/fast_tracers.c`, loaded via `plugins/native_tracers.py` ctypes; 10,000 tracers x 200 ticks, Windows 11, Python 3.15.2, zig cc). Pure Python remains the reference fallback at ~122k-135k tracer-steps/sec and is below the floor by design; the native kernel is bit-identical to the pure-Python reference (`tests/test_native_tracers.py`) and is regression-gated in the CI `native-kernel` job (`tools/bench_tracers.py` exits non-zero below 1e6/s).

## Benchmark hygiene

- Always state Python version, hardware, tick count, and parameter file.
- Benchmark tables for controllers must report all four baselines: real connectome, degree-matched shuffled wiring, uniform random graph, plain MLP of equal parameter count. If the connectome does not beat shuffled wiring on a task, the row says so.
- Do not compare against numbers measured with different parameter files; record the config hash from `run_start`.
