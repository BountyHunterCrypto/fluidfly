<!-- SPDX-License-Identifier: CC0-1.0 -->
# FLUIDFLY Gate 6 scheme — plugins and full CNS data (items 1 and 2)

Date: 2026-12-21. Repository: https://github.com/BountyHunterCrypto/fluidfly.

This document describes the two Gate 6 work items completed in this pass:

1. **Optional plugins** for economy, genetics, evolution, power, reproduction,
   exploration, and extinction/refugia (acceptance criteria E1–E11).
2. **Full CNS data manifest entries** for MaleCNS v1.0, BANC v888, and the
   FlyWire v783 synapse and skeleton tables, with verified SHA-256 hashes,
   licenses, and retrieval dates, plus a **`brain.full_cns_artifact`** config
   path that loads a compiled CSR connectome into the `full-cns` backend.

Performance (Q4), installers/tags, five-run CI evidence, and independent A7
verification remain separate Gate 6 items; see `GATE_STATUS.md`.

---

## 1. Plugin architecture

```
adapters/*  ->  ports/  ->  core/          (never imports plugins/)
host / adapter / tool  ->  plugins/        (optional, outside core)
```

- `core/` must keep running when `plugins/` is deleted. `tests/test_docs.py`
  scans core ASTs for plugin/content identifiers, and
  `tools/gate6_plugins_demo.py` scans core imports for `plugins`.
- Plugins depend only on the Python standard library; they accept any RNG
  object with `next_f64()` / `next_gauss()` (for example `core.math.PCG64`
  streams from `derive_stream(seed, name)`).
- Plugins own no global mutable state. Every mutable object exposes
  `state_dict()` (or immutable value objects such as `Genome`) so a host can
  checkpoint deterministically.
- The creature-sim adapter (`adapters/game/creature_sim.py`) keeps its own
  self-contained E3–E11 contracts so the adapter can launch from config with
  no extra imports. `plugins/` is the reusable host-side layer for other
  adapters and tools; the two are tested independently.

### 1.1 `plugins/genetics.py`

| API | Contract |
|---|---|
| `GENE_COUNT = 40`, `GENE_RANGES` | Every genome has 40 genes with explicit `(lo, hi)` ranges (default `[0, 1]`). |
| `Genome(genes, ranges)` | Frozen dataclass; rejects wrong length, non-finite values, and out-of-range genes with `ValueError`. |
| `Genome.random(rng, ranges)` / `random_genome(rng)` | Uniform draw per gene range. |
| `Genome.mutate(rng, rate=0.1, sigma=0.05)` | Per-gene mutation probability `rate`; Gaussian step `sigma * (hi - lo) * N(0,1)`; clamped to the gene's own range. |
| `Genome.with_gene(index, delta)` | Clamped single-gene edit (used by item pickup). |
| `to_dict()` / `from_dict()` | Round-trips genes and ranges exactly. |
| `PleiotropyTable` | Many-to-many gene→trait effects over 10 traits: `size`, `speed`, `metabolism`, `digestion`, `sense`, `aggression`, `social`, `caution`, `plasticity_rate`, `fecundity`. Several genes affect multiple traits and several traits have multiple genes. |
| `plasticity_cost(delta, cost_coeff=1.0)` | `cost_coeff * sum(abs(delta))` — depends on change, never on expression level. |
| `plasticity_step(genome, target_genes, rate, cost_coeff)` | Moves each gene toward target by at most `rate`, clamps to range, returns `(new_genome, cost)` where cost is computed from the **actual clamped deltas**. |

E5 proof: two genomes at expression levels 0.9 and 0.1 given the same −0.1
delta per gene both cost 4.0; a zero delta costs 0.0.

### 1.2 `plugins/items.py`

- `ITEM_CATALOG` has **40** `ItemSpec` entries (`item_00` … `item_39`).
- Every item is a **force term**: `force_term = {"kind", "axis", "magnitude"}`
  with `kind` in `thrust, drag, lift, torque, attract, repel,
  viscosity_shift, pressure_bias` and `axis` in `x, y, z, yaw`.
- `overlap_rule` is one of `additive`, `max`, `replace`.
- `to_wire(item)` emits canonical `fluidfly-item-v1`:
  `{wire_format, item_id, name, cost, force_term, overlap_rule, gene_index, delta}`.
- `overlap_force_terms(terms)` combines terms keyed by `(kind, axis)`:
  `additive` sums magnitudes, `max` keeps the largest, `replace` keeps the
  last. Accepts wire dicts or raw `force_term` mappings.
- `apply_item_to_genome(genome, item)` edits exactly one gene and returns a
  new `Genome`. There is no inventory field or count (E9).

### 1.3 `plugins/economy.py`

- Named faucets: `FAUCETS = (forage, delivery, market_sale, refugia_grant)`.
- Named sinks: `SINKS = (metabolism, market_purchase, plasticity, upkeep)`.
- `AntiIdleFarm(window_ticks=20, decay=0.5, floor=0.125)` tracks `(faucet,
  context)` claims; repeated claims within the window multiply the payout by
  `max(floor, decay ** repeats)`; after the window the multiplier resets to 1.
- `CurrencyLedger(balance=0.0, anti_idle=None)`:
  - `earn(faucet, amount, context="default", tick=0)` validates faucet and
    finite non-negative amount, applies the anti-idle multiplier, records the
    claim, updates `faucets[faucet]`, returns the granted amount.
  - `spend(sink, amount)` validates sink and amount; returns `False` without
    changing balance when funds are insufficient.
  - `state_dict()` serializes balance, faucet/sink totals, and anti-idle state.
- `Market(catalog=ITEM_CATALOG)` validates 40 items; `buy(ledger, genome,
  item_id, tick=0)` spends through `market_purchase`, applies the item to the
  genome, records a `MarketTrade`, and returns `(new_genome, wire_term)`.
  Insufficient funds raises `ValueError` (no partial mutation).

### 1.4 `plugins/power.py`

- `POWER_TRACKS = (locomotion, foraging, defense, social, cognition)`.
- Each track has a named hard counter:
  `entanglement, starvation, predation, isolation, overload`.
- `PowerTrack` has `level`, `counter`, `counter_threshold`; when
  `counter >= counter_threshold`, `countered` is true and `effective_level`
  is 0 even if the level is high. `clear_counter()` restores the level.
- `PowerSystem(counter_threshold=3)` exposes `track`, `increment`,
  `apply_counter`, `effective_level`, `is_countered`, `state_dict`.

### 1.5 `plugins/reproduction.py`

- `CarryingCapacity(capacity, floor_probability=0.05)`: birth probability is a
  logistic curve `1 / (1 + exp((n - capacity) / max(1, 0.25*capacity)))`
  floored at `floor_probability`. It never reaches zero, so there is **no hard
  cap**. `should_reproduce(rng, population, energy, energy_threshold)` returns
  `False` below threshold, otherwise a deterministic `rng.next_f64()` draw.
- `Refugia(capacity=8)`: bounded store of `Genome` objects; `store` returns
  `False` when full; `take_for_reseed(count)` removes and returns genomes.
- `ExtinctionManager(refugia)`: `update_population(name, n)` marks a clade
  extinct when `n == 0`; `reseed_if_extinct(name, count)` only reseeds from
  refugia. If refugia are empty the clade stays extinct — no spontaneous
  resurrection (E11).

### 1.6 `plugins/exploration.py`

- `NoveltyExplorer(width, height)` keeps a visit-count grid.
- `observe(x, y)` increments visits; `novelty(x, y) = 1 / (1 + visits)`;
  `novelty_map()` returns the full grid.
- `choose_neighbor(x, y, neighbors, rng, temperature=1.0)` samples neighbors
  with weights `exp(novelty / temperature)` — driven only by the novelty
  signal, with no hardcoded waypoints (E8).

### 1.7 Acceptance mapping

| Criterion | Where | Evidence |
|---|---|---|
| E1 core boots with plugins absent | core has no plugin imports; all Engine tests run without plugins | `tools/gate6_plugins_demo.py` AST check, `tests/test_docs.py` |
| E2 no content identifiers in core | core AST scan | `tests/test_docs.py` |
| E3 named faucets/sinks + anti-idle-farm | `plugins/economy.py` | `tests/test_plugins.py::EconomyTests` |
| E4 every item is a force term + wire format + overlap | `plugins/items.py` | `ItemTests` |
| E5 plasticity cost scales with delta, not level | `plugins/genetics.py` | `GeneticsTests::test_plasticity_cost_scales_with_delta_not_level` |
| E6 soft carrying capacity, no hard cap | `plugins/reproduction.py` | `ReproductionExtinctionTests` |
| E7 five power tracks each with a hard counter | `plugins/power.py` | `PowerTests` |
| E8 novelty-driven exploration, no waypoints | `plugins/exploration.py` | `ExplorationTests` |
| E9 item pickup edits genome, no inventory | `plugins/items.py` | `ItemTests::test_item_pickup_edits_genome_no_inventory` |
| E10 any random valid genome round-trips | `plugins/genetics.py` | 100 random round-trips + mutation bounds in `GeneticsTests` |
| E11 extinction/refugia/clade-at-zero defined | `plugins/reproduction.py` | `ReproductionExtinctionTests` |

`tools/gate6_plugins_demo.py` runs every criterion above offline and prints
`GATE 6 PLUGINS OK`.

---

## 2. Full CNS data manifest

`data/manifest.yaml` remains the single source of truth. Each new entry has
`url`, `license`, `retrieved` (per-entry ISO date), `sha256` verified by
streaming the whole file, `size_bytes` verified against `Content-Length`,
`minconf`, `consumers`, `tier: stream`, `profiles: [full]`, `subdir`,
`filename`, and `notes`. None of these files are committed; they are streamed,
verified, compiled, and pruned.

### 2.1 New entries (profile `full`)

| ID | Dataset | Bytes | License | Retrieved |
|---|---|---:|---|---|
| `malecns_v1_0_connectome_weights` | MaleCNS v1.0 connection weights (minconf 0.5) | 1,051,241,946 | CC-BY-4.0 | 2026-12-21 |
| `malecns_v1_0_annotations` | MaleCNS v1.0 body annotations | 14,483,314 | CC-BY-4.0 | 2026-12-21 |
| `malecns_v1_0_neurotransmitters` | MaleCNS v1.0 predicted transmitters | 43,282,834 | CC-BY-4.0 | 2026-12-21 |
| `banc_v888_meta` | BANC v888 per-neuron metadata | 57,550,730 | CC-BY-4.0 | 2026-12-21 |
| `banc_v888_edgelist_v3` | BANC v888 neuron-to-neuron edgelist (v3) | 359,161,658 | CC-BY-4.0 | 2026-12-21 |

**Still pending (not in manifest, no unverified hash recorded):**

- FlyWire v783 synapse tables: canonical Zenodo 10676866
  `flywire_synapses_783.feather` (9,492,998,242 bytes, CC BY 4.0) and the
  harmonized Lee Lab `compiled_data/fafb_783/fafb_783_synapses.parquet`
  (2,043,922,885 bytes, CC BY 4.0). An early partial stream of the Zenodo file
  (70,235,992 bytes) was discarded; the network throttled both streams before a
  complete SHA-256 could be verified.
- FlyWire v783 skeleton table: Zenodo 10877326
  `sk_lod1_783_healed_ds2.parquet` (5,355,543,468 bytes, CC BY 4.0). A partial
  Range download reached 512 MiB before the throttled stream stalled; it was
  deleted and not recorded.
- MaleCNS `syn-points-male-cns-v1.0-minconf-0.5.feather` (13.06 GB) and BANC
  v888 `banc_888_synapses_v3_enriched.parquet` (19.73 GB).

Exact SHA-256 values and URLs are in `data/manifest.yaml` and `PROVENANCE.md`.
`tests/test_manifest.py` asserts the entries exist, are `CC-BY-4.0`, live only
in the `full` profile, and that every file/repo entry has a `retrieved` date.

### 2.2 Licenses and citations (verified 2026-12-21)

- **MaleCNS v1.0** — FlyEM (HHMI Janelia), University of Cambridge, MRC LMB,
  Google Research; CC BY 4.0 per https://male-cns.janelia.org/download/.
  Cite Berg S. et al. (2026) *Cell* 189(18):5504–5526.e15,
  doi:10.1016/j.cell.2026.08.015. Release v1.0 (2026-06-08).
- **BANC v888** — Bates A.S. et al. (2026) *Nature*,
  doi:10.1038/s41586-026-10735-w; CC BY 4.0 per the Harvard Dataverse deposit
  doi:10.7910/DVN/7WTH1N and the Lee Lab GCS bucket. The GCS bucket is mutable;
  the SHA-256 in the manifest pins the exact bytes retrieved on 2026-12-21.
- **FlyWire v783 synapses** (pending verification) — Zenodo record 10676866,
  license CC BY 4.0 per the Zenodo API; Dorkenwald S. et al. (2024) *Nature*
  634:124–138. The Lee Lab `compiled_data/fafb_783/fafb_783_synapses.parquet`
  is a harmonized Parquet form under the same CC BY 4.0 terms. Both remain out
  of the manifest until a complete SHA-256 can be verified.
- **FlyWire v783 skeletons** (pending verification) — Zenodo record 10877326
  ("Supplemental Files for Schlegel et al., Nature (2024)"), license CC BY 4.0
  per the Zenodo API; Schlegel P. et al. (2024) *Nature* 634:139–152.
- The FlyWire portal/Codex data is generally CC BY-NC 4.0; `data/compile.py
  --commercial` refuses any manifest entry whose license contains a
  non-commercial marker, and all current manifest entries pass that check.

### 2.3 Verification method

The hashes were computed on 2026-12-21 by streaming each file completely over
HTTPS with SHA-256 and checking the byte count against the upstream
`Content-Length`. An early partial attempt at the canonical Zenodo
`flywire_synapses_783.feather` (70,235,992 bytes) and a partial Range download
of the Zenodo skeleton (512 MiB) were discarded, not recorded; the host network
throttled those streams to kilobytes per second before completion. Fetches were
forced onto IPv4 (`curl -4` or an IPv4-only resolver) because the IPv6 route
here was slower. `data/fetch.py --verify-all --id <id>` re-runs the same check
and fails on size or hash drift once an entry is added.

### 2.4 Profiles and storage

- `minimal` and `core` profiles are unchanged (2 and 6 files respectively).
- `full` adds the five verified entries above (~1.53 GB raw files); once the
  pending FlyWire synapse/skeleton tables are verified, `full` would grow to
  roughly 9.9–16.4 GB depending on which synapse table is used. Pull `full` only
  on scratch/cloud disk.
- No raw table is ever committed; `scripts/size.py` ceilings remain green.

---

## 3. `brain.full_cns_artifact` config path

### 3.1 Schema

`brain.full_cns_artifact` is an optional string (default `""`) in schema v3:

- empty: `full-cns` falls back to the deterministic synthetic graph (existing
  behavior);
- non-empty: must be a string without NUL bytes, and is only valid when
  `brain.backend == "full-cns"` (otherwise `ConfigError`);
- older v3 configs that omit the key still validate (default `""`);
- `params/fluidfly-1.0.json` includes `"full_cns_artifact": ""` and
  `docs/PARAMETERS.md` is regenerated from the schema.

Example:

```json
{
  "agents": {"enabled": true, "count": 8, "sense_radius_m": 2.0},
  "brain": {
    "enabled": true,
    "backend": "full-cns",
    "n_neurons": 64,
    "subsample": 0,
    "full_cns_artifact": "artifacts/compiled/flywire_v783_n20000",
    "kc_cells": 64,
    "kc_k": 6,
    "clock_hz": 240.0,
    "decimation_ms": 15.0,
    "fan_in_normalization": "per_neuron",
    "plasticity_enabled": false,
    "drive_gain": 2000.0
  }
}
```

### 3.2 Engine behavior

When `brain.enabled` is true and `brain.backend == "full-cns"` with a non-empty
`full_cns_artifact`:

1. `core.sim.engine.Engine` resolves the path; a missing path raises
   `FileNotFoundError` before the run starts.
2. `core.brain.load_compiled_artifact(path)` loads `shard_00000` from the
   compiled artifact directory (or a shard directory directly).
3. `make_substrate("full-cns", ..., graph=graph)` builds `FullCNSSubstrate`
   with the loaded `CSRGraph`, 15 ms decimation, 240 Hz clock, and configured
   fan-in normalization.
4. The run is deterministic: the same artifact bytes + seed + config produce
   the same state hash (`tests/test_brain.py::
   test_engine_full_cns_loads_artifact_from_config`).

The compiled artifact format is produced by `data/compile.py`:

```
artifacts/compiled/<name>/
  artifact.json
  shard_00000/
    meta.json
    neuron_ids.bin
    csr_indptr.bin
    csr_indices.bin
    csr_data.bin
```

`data/compile.py` currently reads the FlyWire v783 Parquet schema
(`Presynaptic_Index`, `Postsynaptic_Index`, `Excitatory x Connectivity`).
MaleCNS and BANC tables are in the manifest with verified hashes for future
schema adapters; they are not claimed to compile through the FlyWire reader
yet.

---

## 4. Verification commands

```bash
python tools/check_core_purity.py          # core purity: OK (31 files)
python -m unittest tests.test_plugins -v   # 14 plugin tests
python tools/gate6_plugins_demo.py         # GATE 6 PLUGINS OK (E1-E11)
python -m unittest tests.test_manifest -v  # manifest validation incl. new entries
python -m unittest tests.test_config tests.test_brain -v
python scripts/gen_params_doc.py --check
python scripts/size.py
python scripts/ff.py native-kernel         # optional C kernel (ziglang/gcc/clang)
python scripts/ff.py bench                 # Q4 floor: PASS with native kernel
python scripts/ff.py test                  # full local gate
```

## 5. Honest limits

- FlyWire v783 synapse and skeleton tables are **not** in the manifest yet
  (network throttling prevented complete verified streams), nor are the huge
  per-synapse point tables for MaleCNS
  (`syn-points-male-cns-v1.0-minconf-0.5.feather`, 13.06 GB) and BANC v888
  (`banc_888_synapses_v3_enriched.parquet`, 19.73 GB).
- MaleCNS and BANC connectivity tables do not yet have a compiler adapter;
  `data/compile.py` reads FlyWire v783 columns.
- `brain.subsample` remains a declared config field; the artifact loader uses
  shard 0 as compiled, and multi-shard selection is not yet wired to
  `subsample`.
- `plugins/` is optional and not imported by the engine; wiring it into the
  creature-sim adapter or a dedicated evolution host is left to adapters.
- Q4 (1e6 tracer-steps/sec) is met by the optional bit-identical native kernel
  (`native/fast_tracers.c`, `plugins/native_tracers.py`, `scripts/build_fast_tracers.py`;
  16.3-17.5M/s on repeated single-core runs, pure Python ~122k/s fallback), and
  the native PyInstaller executable (`scripts/build_native.py`) is wired into
  CI. MSI/PKG/DEB installers/tags, five consecutive CI runs, and independent A7
  verification remain open in `GATE_STATUS.md`. Native build outputs are
  gitignored; build tools (PyInstaller, ziglang/gcc/clang) are optional.
