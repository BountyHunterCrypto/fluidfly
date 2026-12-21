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
| `sha256` | 64 lowercase hex characters; verified before use |
| `size_bytes` | Expected byte count |
| `minconf` | Minimum confidence threshold used by the compiler (0.0 if not applicable) |
| `consumers` | Non-empty list: `brain`, `compile`, etc. |
| `tier` | `stream`, `compile_only`, `release`, or `kaggle` |
| `profiles` | Which bundle profiles include it: `minimal`, `core`, `full` |
| `subdir`, `filename` | Destination path under the bundle root |
| `notes` | Human context |

Each `repos` entry: `id`, `url`, `ref`, `license`, `profiles`, `dest`, `notes`. Repos are cloned with git when available, otherwise fetched as GitHub tarballs.

## Profiles

| Profile | Files | Repos | Approx size |
|---|---|---|---:|
| `minimal` | Eon connectivity Parquet + neuron CSV | none | 104 MB |
| `core` | `minimal` + Shiu neuron list + FlyWire proofread connections + root IDs + annotations | Eon `fly-brain`, Shiu `Drosophila_brain_model` | 1.77 GB including repos (992.5 MB raw files) |
| `full` | `core` (Phase 6 adds synapse/skeleton/CNS entries) | `core` + FlyGym, FlyBody, Flyvis, FlyControl | Phase 6 |
| `repos` | none | all six repos | Phase 6 |

## Fetch behavior

- `data/fetch.py` verifies SHA-256 before accepting a file.
- Partial downloads resume with HTTP `Range`. If a server ignores Range, the partial file is truncated and restarted.
- Retries use exponential backoff on 408/425/429/500/502/503/504 and network errors.
- A missing or hash-mismatched file is a typed error (`HashMismatchError`, `SizeMismatchError`, `DownloadError`), never a silent skip.
- `--hash-only` and `--verify-all` stream and hash without saving anything. The weekly workflow uses this to detect upstream drift.
- `bundle/` is gitignored scratch. `python scripts/clean_local.py` removes it; `--keep-bundle` preserves it.

## Compile behavior

`data/compile.py` reads the FlyWire v783 connectivity Parquet in batches, selects an induced shard of `--subset` neurons, aggregates duplicate edges, normalizes each postsynaptic neuron's incoming weights so the sum of absolute weights equals `--target-fan-in-sum` (default 1.0), and emits:

- `neuron_ids.bin` — int64 little-endian global neuron IDs
- `csr_indptr.bin` — int32 little-endian, length `n+1`
- `csr_indices.bin` — int32 little-endian presynaptic local indices
- `csr_data.bin` — float32 little-endian normalized signed weights
- `meta.json` — deterministic config, counts, fan-in stats, file hashes
- `artifact.json` — root manifest with shard hashes

Same manifest hash + same compile config => byte-identical artifact. The compiler enforces an output/input ratio of at least 20x by default; a full 138k-neuron compile needs `--allow-low-ratio` and is not a Release-sized shard.

Measured Gate 2 run (`--subset 20000`):

```text
input_bytes  = 104,270,629
output_bytes =   2,787,075
ratio        =       37.41x
nnz          =     318,232
artifact.json SHA-256 = 1f7053dcb0ee33b9043747150c98d4b024fa1bdfee651157f0ad79d4b6064995
```

## Why the core bundle is only ~1 GB of raw data

The 9.5 GB FlyWire synapse table, 5.4 GB skeleton parquet, MaleCNS v1.0 (brain + VNC), and BANC v888 (brain + VNC) are the Phase 6 sources for the `full-cns` backend and full compile. They are not needed to establish Gate 1/2 determinism and are deliberately not pulled into the current core profile. When added to the manifest, they get the same treatment: stream, hash, compile, prune.

## Licenses and attribution

- FlyWire v783 Zenodo records 10676866 and 10877326: CC BY 4.0.
- FlyWire portal/Codex data: generally CC BY-NC 4.0; check before commercial use. The `--commercial` build mode will refuse CC BY-NC portal exports.
- MaleCNS v1.0 and BANC v888: CC BY 4.0.
- Eon `fly-brain` code: GPL-2.0-or-later; never linked into core, only invoked as an optional subprocess.
- Shiu code: MIT. FlyGym/FlyBody/FlyControl: Apache-2.0. Flyvis: MIT.

Cite the dataset papers and state the version whenever you use these data. See `PROVENANCE.md`.
