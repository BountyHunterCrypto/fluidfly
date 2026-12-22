<!-- SPDX-License-Identifier: CC0-1.0 -->
# Full-profile data run (2026-12-21): verified fetch and real MaleCNS/BANC compiles

This log records how the `full` profile was pulled end to end on a throttled
link, how the Arrow IPC formats were verified without downloading first, and
the deterministic 20k-neuron compiles produced from real MaleCNS v1.0 and
BANC v888 data. Raw data stayed in gitignored `bundle/`; nothing in this
document is a committed dataset.

## 1. Schema discovery without full downloads

Parquet footers are not usable here because the upstream files are Arrow IPC
(`ARROW1` magic). An HTTP Range reader fetched only the Arrow IPC footer and
first record batch (a few MiB) to learn exact column names and batch counts:

| Entry | Size (bytes) | Batches | Columns used |
|---|---|---|---|
| `malecns_v1_0_connectome_weights` | 1,051,241,946 | 2,318 x 65,536 rows | `body_pre:int64`, `body_post:int64`, `weight:int64` |
| `malecns_v1_0_annotations` | 14,483,314 | (211,577 rows) | `bodyId:int64` |
| `banc_v888_meta` | 57,550,730 | 3 batches, 188,508 unique ids | `banc_888_id:string` (digit strings) |
| `banc_v888_edgelist_v3` | 359,161,658 | 208 x 65,536 rows | `pre:string`, `post:string`, `count:int32`, `norm:double` |

`data/compile.py` was extended with `--input-format arrow-malecns` and
`--input-format arrow-banc`; digit-string BANC ids are converted to sorted
int64 `neuron_ids.bin`; weights use `norm` (falling back to `count`); each
format carries its own CC BY 4.0 attribution in `artifact.json` and shard
`meta.json`.

## 2. Verified fetch

Standard `data/fetch.py` verified resume worked for the smaller files:

```text
banc_v888_meta              57,550,730 bytes  sha256 60a7c225...d6265f  OK
banc_v888_edgelist_v3      359,161,658 bytes  sha256 8c296e94...4be64b  OK  (~100-125 KB/s, ~50 min)
malecns_v1_0_annotations    14,483,314 bytes  sha256 2177e246...a9a3b2  OK  (~67 KB/s, ~3.5 min)
```

The 1.05 GB MaleCNS weights file was throttled to ~35 KB/s on a single stream
(~8 hours). Workaround: a one-off 16-thread HTTP Range downloader resumed from
the 56,623,104-byte prefix already written by `fetch.py`, fetched the remaining
bytes in 4 MiB Range chunks, concatenated, and verified the full-file SHA-256
against the manifest. Aggregate throughput rose to ~0.56 MB/s and the file
completed in ~30 minutes:

```text
malecns_v1_0_connectome_weights  1,051,241,946 bytes  sha256 e35da783...a56afc1  OK
malecns_v1_0_neurotransmitters      43,282,834 bytes  sha256 95c92892...879621  OK (16-thread Range, 6 s)
```

Final confirmation (`python data/fetch.py --profile full --dest bundle`) reports
all 11 manifest files then listed cached with matching SHA-256s: FlyWire v783
(6 core files), MaleCNS v1.0 (3 files), BANC v888 (2 files), plus the Eon and
Shiu repo clones. (Two FlyWire v783 tables were hash-verified and added to the
manifest on 2026-12-22; see section 5.)

## 3. Deterministic compiles

### BANC v888 (`--input-format arrow-banc --subset 20000`)

```text
shard 00000 (compiled): neurons=20000 nnz=125750 output=1,247,392 bytes ratio=334.44x
input_bytes=416,712,388 output_bytes=1,247,392 ratio=334.07x
artifact_json_sha256=6f0c8d8e57e85b21dbe1a7371e5c96f95099f3672f7201ab3225c937cb7da2a2
```

Repeat compile was byte-identical; compile wall time ~3 s (warm page cache).
`load_compiled_artifact` yields `n=20000`, `nnz=125750`, graph hash prefix
`d9fe8b9077482b41`; `make_substrate("full-cns", ...)` performed 5 decimated
updates in 20 brain steps with 384 spikes.

### MaleCNS v1.0 (`--input-format arrow-malecns --subset 20000`)

```text
shard 00000 (compiled): neurons=20000 nnz=2549551 output=20,637,810 bytes ratio=51.64x
input_bytes=1,065,725,260 output_bytes=20,637,810 ratio=51.64x
artifact_json_sha256=15e0d4dabb6c9805364acdc217cec35f6367e946a46faddbb99275c92036005d
```

The 51.64x ratio clears the 20x compiler gate without `--allow-low-ratio`.
Compile wall time 15.98 s cold / 26.29 s repeat; repeat compile byte-identical.
`load_compiled_artifact` yields `n=20000`, `nnz=2549551`, graph hash prefix
`e394672240b19b81`; `full-cns` performed 5 decimated updates in 20 brain steps
with 384 spikes.

## 4. Use a compiled artifact in the engine

Set in a config file:

```json
{
  "brain": {
    "enabled": true,
    "backend": "full-cns",
    "full_cns_artifact": "artifacts/compiled/banc_v888_n20000"
  }
}
```

The `full-cns` backend loads shard 0 through `load_compiled_artifact`, applies
15 ms decimation, and normalizes per-neuron fan-in. `--commercial` refuses
CC BY-NC manifest entries; all five full-profile entries then listed are
CC BY 4.0 (and the two FlyWire entries added on 2026-12-22 are CC BY 4.0 too).

## 5. FlyWire tables and still-pending data

On 2026-12-22 the FlyWire v783 harmonized synapse Parquet
(`fafb_783_synapses.parquet`, 2.04 GB, Lee Lab `compiled_data/fafb_783/`) and
the FlyWire v783 skeleton table (`sk_lod1_783_healed_ds2.parquet`, 5.36 GB,
Zenodo 10877326) were fully streamed, SHA-256 verified, and added to
`data/manifest.yaml` under the `full` profile (13 manifest files total). They
were not part of the 2026-12-21 fetch/compile run above and are not compiled by
`data/compile.py` yet.

Still unlisted (no complete verified SHA-256 stream): the canonical raw Zenodo
`flywire_synapses_783.feather` (9.49 GB), MaleCNS `syn-points` (13.06 GB), and
BANC v888 `synapses_v3_enriched.parquet` (19.73 GB).
