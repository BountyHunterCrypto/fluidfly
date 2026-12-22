<!-- SPDX-License-Identifier: CC0-1.0 -->
# FLUIDFLY gate report — Gate 5 complete + Gate 6 hardening

Date: 2026-12-21. Repository: https://github.com/BountyHunterCrypto/fluidfly.

## What shipped

### Gate 5 (ports + five adapters)

- `ports/`: renderer (null/text/canvas), input (null/scripted/tape), clock
  (fixed/stepping), content pack (static/memory), storage (memory/file), metric
  sinks (null/memory/stdout/CSV/JSONL/optional Parquet), conformance kit
  `ports/conformance.py`.
- `adapters/`: headless scenario runner, TUI (ASCII heatmap + metrics + log),
  web dashboard (stdlib HTTP + HTML/JS canvas charts for Re/nu/rendezvous/
  latency histogram/reward/event log/field view + replay scrubber), creature sim
  (40-gene genomes, metabolism, market, terrain, plasticity), notebook
  (fifth-adapter example).
- `docs/ADAPTERS.md`, `tools/gate5_demo.py`, `tests/test_ports.py`,
  `tests/test_adapters.py`, `tests/test_game.py`.

### Gate 6 items 1-2 (plugins and full CNS data)

- **Optional plugins (`plugins/`, never imported by core):**
  - `genetics.py`: 40-gene `Genome` with explicit ranges, `random`, `mutate`,
    `with_gene`, `to_dict`/`from_dict`; `PleiotropyTable` (many-to-many,
    10 traits); `plasticity_cost = coeff * sum(|delta|)` and `plasticity_step`
    returning `(genome, cost)` (E5, E10).
  - `items.py`: 40-item `ITEM_CATALOG`, every item a force term with
    `fluidfly-item-v1` wire format and `additive`/`max`/`replace` overlap;
    `apply_item_to_genome` edits one gene, no inventory (E4, E9).
  - `economy.py`: named faucets (`forage`, `delivery`, `market_sale`,
    `refugia_grant`) and sinks (`metabolism`, `market_purchase`, `plasticity`,
    `upkeep`); `AntiIdleFarm` diminishing returns; `Market.buy` spends and edits
    genome (E3).
  - `power.py`: five tracks (`locomotion`, `foraging`, `defense`, `social`,
    `cognition`) each with a named hard counter (`entanglement`, `starvation`,
    `predation`, `isolation`, `overload`); countered track has effective level 0
    (E7).
  - `reproduction.py`: soft logistic `CarryingCapacity` with positive floor (no
    hard cap), bounded `Refugia`, `ExtinctionManager` with explicit
    clade-at-zero extinction and refugia-only reseed (E6, E11).
  - `exploration.py`: `NoveltyExplorer` visit-count novelty with weighted
    neighbor choice and no hardcoded waypoints (E8).
  - Tests: `tests/test_plugins.py` (14 tests). Demo:
    `tools/gate6_plugins_demo.py` (AST-scans core for plugin imports and prints
    `GATE 6 PLUGINS OK`); wired into `scripts/ff.py test/demo/gate6`,
    `Makefile gate6`, and the `pr.yml` gate job.
- **Full CNS manifest (`full` profile):** verified full-stream SHA-256,
  `Content-Length`-checked size, CC-BY-4.0 license, and per-entry `retrieved`
  date for `malecns_v1_0_connectome_weights` (1,051,241,946 bytes),
  `malecns_v1_0_annotations` (14,483,314), `malecns_v1_0_neurotransmitters`
  (43,282,834), `banc_v888_meta` (57,550,730), and `banc_v888_edgelist_v3`
  (359,161,658). `data/manifest.py` now requires and validates `retrieved` for
  every file and repo entry; `tests/test_manifest.py` covers the new entries and
  profile isolation.
- **`brain.full_cns_artifact`:** optional schema-v3 string (default `""`), only
  valid with `brain.backend == "full-cns"`; `Engine` loads a compiled CSR
  artifact directory via `load_compiled_artifact` (shard 0); missing path raises
  `FileNotFoundError`; non-`full-cns` backend with a path raises `ConfigError`.
  `params/fluidfly-1.0.json` and `docs/PARAMETERS.md` updated;
  `tests/test_brain.py::test_engine_full_cns_loads_artifact_from_config`,
  `tests/test_config.py`.
- **Docs:** `docs/GATE6_SCHEME.md` documents both items; README, DATA.md,
  PROVENANCE.md, GATE_STATUS.md, CHANGELOG.md, AI_HANDOFF.md updated.

### Gate 6 hardening

- **E3-E11 contracts** in `adapters/game/creature_sim.py`:
  - named faucets/sinks + anti-idle-farm diminishing returns;
  - every market item is a force term with `fluidfly-item-v1` wire format and
    additive/max/replace overlap rule;
  - five power tracks each with a named hard counter applied per tick;
  - soft carrying-capacity birth probability with floor (no hard cap);
  - novelty-driven exploration via `SparseKC` (no hardcoded waypoints);
  - market purchases edit the genome (no inventory count);
  - extinction flag, refugia storage, and explicit reseed-at-zero;
  - 100 random genome round-trip property checks.
- **Offline binary:** `scripts/build_binary.py` builds `dist/fluidfly.pyz`
  (stdlib zipapp with embedded params); `fluidfly_cli.py`; `make binary`,
  `make all` builds binary first; `tests/test_binary.py` runs `version` and
  `demo --ticks 5`.
- **Coverage gate:** `tools/coverage_check.py` via coverage.py; measured
  **core 91.97% (2737/2976) / overall 88.47% (4290/4849)** (floors 80/60);
  `pr.yml` coverage job.
- **Commercial/attribution:** `data.manifest.check_commercial`,
  `data/compile.py --commercial`, README "Data attribution", attribution field
  in `artifact.json` and shard `meta.json`; tests.
- **Benchmark:** `tools/bench_tracers.py`: pure Python ~122k-135k tracer-steps/sec; optional bit-identical native kernel **13-17.5M tracer-steps/sec** on repeated single-core runs (latest 13,067,113/s; initial 5.77M/s under load; Q4 1e6 floor PASS; recorded in BENCH.md).
- **CI:** PR gate also runs Gate 6 plugins demo, builds/runs zipapp; coverage
  job added; 199 tests.

## Verification

```text
python tools/check_core_purity.py -> OK (32 files, zero forbidden imports)
python -m unittest discover -s tests -> Ran 199 tests ... OK
python tools/coverage_check.py -> core 91.97% (2737/2976), overall 88.47% (4290/4849), coverage OK
python tools/gate6_plugins_demo.py -> GATE 6 PLUGINS OK (E1-E11)
python scripts/ff.py test -> purity, tests, gate1/3/4/5 demos, gate6 plugin demo, baselines, params docs, size all pass
python scripts/ff.py binary -> dist/fluidfly.pyz built and runs (version 0.6.3)
python tools/bench_tracers.py -> pure Python ~122k/s; native kernel 13-17.5M/s; Q4 floor PASS (exit 0)
python scripts/smoke_native.py -> native executable runs version 0.6.3 and demo --ticks 5
```

## Resolved in follow-up (native workarounds)

- **Native standalone executable:** `scripts/build_native.py` (PyInstaller 6.22.3, supports Python 3.15) built and smoke-tested `dist/native/fluidfly.exe` (~161 MB onefile latest build, 161,538,029 bytes, sha256 `4c4f83c6...ab92c3405`; earlier builds 161,357,983, 161,356,244, 161,355,548, and 159,203,072 bytes) locally on Windows; CI `native-binary` job builds/smoke-tests Ubuntu/Windows/macOS. `make native` / `scripts/ff.py native`.
- **Q4 throughput floor:** optional native kernel `native/fast_tracers.c` built with ziglang/gcc/clang (`scripts/build_fast_tracers.py`), loaded via `plugins/native_tracers.py` ctypes. Bit-identical positions and RNG state vs pure Python; **13-17.5M tracer-steps/sec** on repeated single-core runs (initial 5.77M/s under load) vs 1e6 floor. CI `native-kernel` job builds, tests, and runs the floor; `tools/bench_tracers.py` exits 0.
- **L5 attribution on every export:** `core/record/attribution.py` `ATTRIBUTION_TEXT` is emitted in `run_start` event data, snapshot v2 wrappers, metric sink headers/comments/metadata (stdout, CSV, JSONL, Parquet), and compiled data artifacts; README has the attribution section. Tests: `test_attribution_header_on_event_log_snapshot_metrics`, metric/snapshot tests. Gate 1 log SHA-256 is now `20039a37...` (event bytes 162,471).

## Explicitly not done / blocked

- Native build tools are optional: PyInstaller for native exe and ziglang/gcc/clang for native kernel; offline pure-Python `make` still builds the zipapp.
- A7 independent fifth-adapter sign-off.
- Full CNS manifest: MaleCNS v1.0 (weights/annotations/neurotransmitters), BANC
  v888 (meta, v3 edgelist), FlyWire v783 harmonized synapse Parquet
  (`fafb_783_synapses.parquet`, 2,043,922,885 bytes), and FlyWire v783 skeleton
  table (`sk_lod1_783_healed_ds2.parquet`, 5,355,543,468 bytes) are recorded
  with verified SHA-256, CC-BY-4.0 license, and per-entry retrieval date (13
  manifest files total; FlyWire entries verified 2026-12-22). The canonical raw
  Zenodo `flywire_synapses_783.feather` (9.49 GB), MaleCNS `syn-points`
  (13.06 GB), and BANC v888 `synapses_v3_enriched.parquet` (19.73 GB) remain
  unlisted (no complete verified stream).
- MaleCNS v1.0 and BANC v888 compile adapters are written (`--input-format
  arrow-malecns|arrow-banc`). The `full` profile was pulled end to end for the
  11 files then listed (all cached + SHA-256-verified; MaleCNS weights fetched
  via 16-thread HTTP Range chunks at ~0.56 MB/s and full-file verified). Real
  BANC (20,000 neurons, 125,750 nnz, 1,247,392 bytes, 334.07x, artifact SHA-256
  `6f0c8d8e...`) and MaleCNS (20,000 neurons, 2,549,551 nnz, 20,637,810 bytes,
  51.64x, artifact SHA-256 `15e0d4da...`) shards compiled deterministically
  and load/run in `full-cns`. The FlyWire synapse/skeleton tables are verified
  in the manifest but not yet compiled.
- S11 service account scoping, Z2 independent fresh-reader sign-off
  (clean-clone quickstart automated run passed). S10 was observed on 5 green
  verify runs (drift issue only on integrity exit 2) and Q5 audit passes with
  5 consecutive green main runs for all six workflows (`tools/workflow_audit.py`).
- Resolved: S6 compile resume; P9 degradation latency (cross-platform stable
  probe, 7/8/9/16 ticks to 0.2 m); Q2 docstring/README audit; Z5 (marked
  experimental); Z6 (tag `v0.6.3`, release assets published).
