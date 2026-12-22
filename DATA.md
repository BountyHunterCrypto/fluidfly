# DATA.md — FLUIDFLY data tiers for newcomers

## The short version

**No raw source table is ever committed, uploaded to Drive, or put in a Kaggle dataset.** Raw tables are fetched per session, verified, used, and deleted. Persistent storage holds compiled artifacts only.

`data/manifest.yaml` is the single source of truth. `data/fetch.py` streams and verifies. `data/compile.py` turns connectivity into small deterministic CSR shards.

## Tiers

| Tier | Meaning | Where it may live | Examples |
|---|---|---|---|
| `stream` | Raw source table; fetched per session and pruned | Ephemeral cloud disk or local scratch, never persistent | FlyWire Feather, Eon Parquet, synapse tables |
| `compile_only` | Raw table used only by a compile job, never at runtime | Same as `stream` | Full synapse table, skeletons |
| `release` | Compiled artifact, small enough for a GitHub Release asset (<= 2 GB per file) | GitHub Releases | 20k-neuron CSR shard (~2.8 MB) |
| `kaggle` | Derived bulk artifact too large for Releases | Kaggle Dataset (mountable, read-only) | Multi-shard compiled corpus, if ever needed |

## Storage ceilings (CI-enforced by `scripts/size.py`)

| Thing | Ceiling |
|---|---:|
| Any file committed to git | <= 5,000,000 bytes |
| Repo total (committed files) | <= 200,000,000 bytes |
| Git LFS files | 5,000,000–40,000,000 bytes only; total <= 900,000,000 bytes |
| GitHub Release asset | <= 2,000,000,000 bytes per file |
| Local checkout after `make clean-local` | < 200 MB (bundle is removed by default) |

LFS is not for data. A 20k-neuron compiled shard is ~2.8 MB and belongs in a Release, not LFS.

## Manifest schema

Top-level: `version: 1`, `generated`, `files: [...]`, `repos: [...]`.

Each `files` entry:

| Field | Meaning |
|---|---|
| `id` | Stable key used by `--id` and logs |
| `url` | Direct download URL |
| `license` | SPDX-style identifier or short form |
| `retrieved` | ISO date (`YYYY-MM-DD`) the bytes were fetched and hashed (required per entry) |
| `sha256` | 64 lowercase hex characters; verified before use |
| `size_bytes` | Expected byte count |
| `minconf` | Minimum confidence threshold used by the compiler (0.0 if not applicable) |
| `consumers` | Non-empty list: `brain`, `compile`, etc. |
| `tier` | `stream`, `compile_only`, `release`, or `kaggle` |
| `profiles` | Which bundle profiles include it: `minimal`, `core`, `full` |
| `subdir`, `filename` | Destination path under the bundle root |
| `notes` | Human context |

Each `repos` entry: `id`, `url`, `ref`, `license`, `retrieved`, `profiles`, `dest`, `notes`. Repos are cloned with git available, otherwise fetched as GitHub tarballs.

## Profiles

| Profile | Files | Repos | Approx size |
|---|---|---|---:|
| `minimal` | Eon connectivity Parquet + neuron CSV | none | 104 MB |
| `core` | `minimal` + Shiu neuron list + FlyWire proofread connections + root IDs + annotations | Eon `fly-brain`, Shiu `Drosophila_brain_model` | 1.77 GB including repos (992.5 MB raw files) |
| `full` | `core` + MaleCNS v1.0 weights/annotations/neurotransmitters + BANC v888 meta/edgelist + FlyWire v783 harmonized synapse Parquet + FlyWire v783 skeleton table | `core` + FlyGym, FlyBody, Flyvis, FlyControl | ~9.92 GB raw files (scratch only) |
| `repos` | none | all six repos | scratch only |

## Fetch behavior

- `data/fetch.py` verifies SHA-256 before accepting a file.
- Partial downloads resume with HTTP `Range`. If a server ignores Range, the partial file is truncated and restarted.
- Retries use exponential backoff on 408/425/429/500/502/503/504 and network errors.
- A missing or hash-mismatched file is a typed error (`HashMismatchError`, `SizeMismatchError`, `DownloadError`), never a silent skip.
- `--hash-only` and `--verify-all` stream and hash without saving anything. The weekly workflow uses this to detect upstream drift.
- `bundle/` is gitignored scratch. `python scripts/clean_local.py` removes it; `--keep-bundle` preserves it.

## Compile behavior

`data/compile.py` reads a connectivity table in batches, selects an induced shard of `--subset` neurons, aggregates duplicate edges, normalizes each postsynaptic neuron's incoming weights so the sum of absolute weights equals `--target-fan-in-sum` (default 1.0), and emits the CSR shard below. Four input formats are supported (`--input-format`):

| Format | Edge table columns | Neuron id source | Notes |
|---|---|---|---|
| `parquet` | `Presynaptic_Index`, `Postsynaptic_Index`, `Excitatory x Connectivity` | FlyWire completeness CSV (first column) | FlyWire v783; requires `pyarrow` |
| `arrow-malecns` | `body_pre`, `body_post`, `weight` | MaleCNS annotations Arrow IPC `bodyId` | MaleCNS v1.0; requires `pyarrow` |
| `arrow-banc` | `pre`, `post`, `norm` (falls back to `count`) | BANC meta Arrow IPC `banc_888_id` | BANC v888; requires `pyarrow`; digit-string ids are converted to int64 |
| `csv` | `pre,post,weight` | CSV first column | dependency-free smoke fixture |

`--resume` validates existing shard manifests and file SHA-256s and reuses valid shards without streaming their input again (S6). `--input`/`--neurons` default to the bundle paths for the chosen format. Example full-profile compiles:

```bash
python data/compile.py --input-format arrow-banc --subset 20000 --out artifacts/compiled/banc_v888
python data/compile.py --input-format arrow-malecns --subset 20000 --out artifacts/compiled/malecns_v1_0
```

Each format emits:

- `neuron_ids.bin` — int64 little-endian global neuron IDs
- `csr_indptr.bin` — int32 little-endian, length `n+1`
- `csr_indices.bin` — int32 little-endian presynaptic local indices
- `csr_data.bin` — float32 little-endian normalized signed weights
- `meta.json` — deterministic config, counts, fan-in stats, file hashes
- `artifact.json` — root manifest with shard hashes

Same manifest hash + same compile config => byte-identical artifact. The compiler enforces an output/input ratio of at least 20x by default; a full 138k-neuron compile needs `--allow-low-ratio` and is not a Release-sized shard.

Measured real BANC v888 run (`--input-format arrow-banc --subset 20000`, 2026-12-21, after verified fetch of `banc_v888_meta` 57,550,730 bytes and `banc_v888_edgelist_v3` 359,161,658 bytes):

```text
input_bytes  = 416,712,388
output_bytes =   1,247,392
ratio        =      334.07x
neurons      =      20,000
nnz          =     125,750
artifact.json SHA-256 = 6f0c8d8e57e85b21dbe1a7371e5c96f95099f3672f7201ab3225c937cb7da2a2
```

The shard loads as a `CSRGraph` (state hash prefix `d9fe8b9077482b41`) and runs in the `full-cns` backend. A repeat compile was byte-identical.

Measured real MaleCNS v1.0 run (`--input-format arrow-malecns --subset 20000`, 2026-12-21, after verified fetch of weights 1,051,241,946 bytes, annotations 14,483,314 bytes, neurotransmitters 43,282,834 bytes):

```text
input_bytes  = 1,065,725,260
output_bytes =    20,637,810
ratio        =        51.64x
neurons      =        20,000
nnz          =     2,549,551
artifact.json SHA-256 = 15e0d4dabb6c9805364acdc217cec35f6367e946a46faddbb99275c92036005d
```

The shard loads as a `CSRGraph` (state hash prefix `e394672240b19b81`) and runs in `full-cns`; a repeat compile was byte-identical. `fetch.py --profile full` reported all 11 manifest files then listed cached and SHA-256-verified locally, so the `full` profile was pulled end to end on 2026-12-21 (raw data remains gitignored in `bundle/`). FlyWire v783 harmonized synapse Parquet and skeleton table were hash-verified and added on 2026-12-22 (13 manifest files total).

Measured Gate 2 run (`--subset 20000`):

```text
input_bytes  = 104,270,629
output_bytes =   2,787,075
ratio        =       37.41x
nnz          =     318,232
artifact.json SHA-256 = 1f7053dcb0ee33b9043747150c98d4b024fa1bdfee651157f0ad79d4b6064995
```

## Why the core bundle is only ~1 GB of raw data

The full CNS sources are now listed in `data/manifest.yaml` under the `full` profile with verified SHA-256 hashes, licenses, and per-entry retrieval dates:

- MaleCNS v1.0 (CC BY 4.0): `connectome-weights-male-cns-v1.0-minconf-0.5.feather` (1.05 GB), body annotations (14.5 MB), predicted neurotransmitters (43.3 MB).
- BANC v888 (CC BY 4.0): `banc_888_meta.feather` (57.6 MB) and `banc_888_edgelist_simple_v3.feather` (359 MB).
- FlyWire v783 (CC BY 4.0): harmonized Lee Lab `fafb_783_synapses.parquet` (2.04 GB) and `sk_lod1_783_healed_ds2.parquet` (5.36 GB, Zenodo 10877326).

They are not needed to establish Gate 1/2 determinism and are deliberately excluded from the `minimal`/`core` profiles. Pull the `full` profile only on scratch or cloud disk, then stream, verify, compile, and prune. The canonical raw Zenodo `flywire_synapses_783.feather` (9.49 GB), the 13.06 GB MaleCNS synapse-point table, and the 19.73 GB BANC v888 per-synapse table are **not** in the manifest yet: no complete verified SHA-256 stream was recorded for them. See `docs/GATE6_SCHEME.md`.

`brain.full_cns_artifact` in the config selects a compiled CSR artifact directory for the `full-cns` backend; `data/compile.py` reads FlyWire v783 Parquet, MaleCNS v1.0 Arrow IPC (`arrow-malecns`), BANC v888 Arrow IPC (`arrow-banc`), and CSV fixtures.

## Licenses and attribution

- FlyWire v783 Zenodo records 10676866 and 10877326: CC BY 4.0.
- FlyWire portal/Codex data: generally CC BY-NC 4.0; check before commercial use. The `--commercial` build mode will refuse CC BY-NC portal exports.
- MaleCNS v1.0 and BANC v888: CC BY 4.0.
- Eon `fly-brain` code: GPL-2.0-or-later; never linked into core, only invoked as an optional subprocess.
- Shiu code: MIT. FlyGym/FlyBody/FlyControl: Apache-2.0. Flyvis: MIT.

Cite the dataset papers and state the version whenever you use these data. See `PROVENANCE.md`.
