# PROVENANCE.md

Per-file provenance for data and third-party components used or referenced by FLUIDFLY. Retrieval date for the Gate 2 bundle: **2026-12-20** (UTC). Raw files are not committed; hashes are recorded in `data/manifest.yaml` and verified by `data/fetch.py`.

## Source files (Gate 2 core bundle)

| ID | Source URL | License | Bytes | SHA-256 | Handling |
|---|---|---|---:|---|---|
| `flywire_v783_eon_connectivity` | https://raw.githubusercontent.com/eonsystemspbc/fly-brain/main/data/2025_Connectivity_783.parquet | CC BY 4.0 (FlyWire data); Eon repo code GPL-2.0-or-later | 100,804,642 | `efeb23fb99098e9c390f6869969b2a121a2ee92c833cfc45ecb2c1d8e1af0347` | Streamed; used as compile input; never committed. Byte-identical to `philshiu/Drosophila_brain_model/Connectivity_783.parquet` (same Git blob SHA `d386555d...`). |
| `flywire_v783_eon_neurons` | https://raw.githubusercontent.com/eonsystemspbc/fly-brain/main/data/2025_Completeness_783.csv | CC BY 4.0 | 3,465,987 | `52b0ac6094cd32c546f8d4c341e094376f48f4e791f8db9b166de5dff8199ea4` | Streamed; defines neuron index order for the connectivity table. |
| `flywire_v783_shiu_neurons` | https://raw.githubusercontent.com/philshiu/Drosophila_brain_model/main/Completeness_783.csv | MIT (repository) | 3,327,347 | `bbb847a4cc2caaa7a16349722d220c087317b946d148d4d592d94d250617a311` | Streamed; original Shiu et al. neuron list. |
| `flywire_v783_proofread_connections` | https://zenodo.org/records/10676866/files/proofread_connections_783.feather?download=1 | CC BY 4.0 | 852,022,274 | `24f960ae3e7d4f8cd30db3b62e99fb5179cc3d1e76d8c155bfb441e9737d3faf` | Streamed; canonical FlyWire v783 edge list (16,847,997 rows). |
| `flywire_v783_root_ids` | https://zenodo.org/records/10676866/files/proofread_root_ids_783.npy?download=1 | CC BY 4.0 | 1,114,168 | `7c7b7e818e9232e5ab64793d52ba20574dbe9da3a6509fbc74193b0f259a01be` | Streamed; root ID array. |
| `flywire_v783_annotations` | https://raw.githubusercontent.com/flyconnectome/flywire_annotations/main/supplemental_files/Supplemental_file1_neuron_annotations.tsv | CC BY 4.0 | 31,720,298 | `b214970b55d2fbe0853bba536fdcb9e28730f4eb7ab06f600491df795da683cd` | Streamed; neuron annotations. |

Dataset citations:

- Dorkenwald S. et al. (2024) *Neuronal wiring diagram of an adult brain.* Nature 634:124–138. doi:10.1038/s41586-024-07558-y.
- Schlegel P. et al. (2024) *Whole-brain annotation and multi-connectome cell typing of Drosophila.* Nature 634:139–152. doi:10.1038/s41586-024-07686-5.
- Eckstein N. et al. (2024) *Neurotransmitter classification from electron microscopy images at synaptic sites in Drosophila melanogaster.* Cell 187:2574–2594.e23. doi:10.1016/j.cell.2024.03.016.

## Code repositories (Gate 2 core bundle)

| ID | URL | Ref / commit | License | Handling |
|---|---|---|---|---|
| `eon_fly_brain` | https://github.com/eonsystemspbc/fly-brain.git | `main` @ `72b04ce` | GPL-2.0-or-later | Cloned into `bundle/repos/`; never linked into core; optional `eon-bridge` subprocess only. |
| `shiu_drosophila_brain_model` | https://github.com/philshiu/Drosophila_brain_model.git | `main` @ `91bdd1e` | MIT | Cloned into `bundle/repos/`; reference LIF implementation. |

## Code repositories (Phase 6 `full` / `repos` profiles)

| ID | URL | License | Handling |
|---|---|---|---|
| `flygym` | https://github.com/NeLy-EPFL/flygym.git | Apache-2.0 | Optional body simulator; not linked into core. |
| `flybody` | https://github.com/TuragaLab/flybody.git | Apache-2.0 | Optional whole-body model. |
| `flyvis` | https://github.com/TuragaLab/flyvis.git | MIT | Optional visual system model. |
| `flycontrol` | https://github.com/THU-NeuroML/FlyControl.git | Apache-2.0 | Optional connectome-plus-interface reference. |

## Gate 6 full-profile sources (verified 2026-12-21 and 2026-12-22)

These entries live in `data/manifest.yaml` under `profiles: [full]` with a verified full-file SHA-256, `Content-Length`-checked size, license, and per-entry `retrieved` date. They are streamed to scratch, never committed.

| ID | Source URL | License | Bytes | SHA-256 | Handling |
|---|---|---|---:|---|---|
| `malecns_v1_0_connectome_weights` | https://storage.googleapis.com/flyem-male-cns/v1.0/connectome-data/flat-connectome/connectome-weights-male-cns-v1.0-minconf-0.5.feather | CC BY 4.0 | 1,051,241,946 | `e35da783d1c686b2b58b3b87cd6a403ae43bfcfba8bff28e08ef752c1a56afc1` | Streamed and hashed; MaleCNS v1.0 connection weights (minconf 0.5). |
| `malecns_v1_0_annotations` | https://storage.googleapis.com/flyem-male-cns/v1.0/connectome-data/flat-connectome/body-annotations-male-cns-v1.0-minconf-0.5.feather | CC BY 4.0 | 14,483,314 | `2177e246113e4cfbf1e7772ec37c6da1955ff22e8063d0b1f833101f99a9a3b2` | Streamed and hashed; MaleCNS v1.0 body annotations. |
| `malecns_v1_0_neurotransmitters` | https://storage.googleapis.com/flyem-male-cns/v1.0/connectome-data/flat-connectome/body-neurotransmitters-male-cns-v1.0.feather | CC BY 4.0 | 43,282,834 | `95c9289220663abeb3409f3ad9e5a7f8a53f8093f5139d15502cd08da8879621` | Streamed and hashed; MaleCNS v1.0 predicted transmitters. |
| `banc_v888_meta` | https://storage.googleapis.com/lee-lab_brain-and-nerve-cord-fly-connectome/compiled_data/banc_888/banc_888_meta.feather | CC BY 4.0 | 57,550,730 | `60a7c2252841c9f05aef0803c84bc3be7802b211f6bd2a40cef123ee3ad6265f` | Streamed and hashed; BANC v888 per-neuron metadata. |
| `banc_v888_edgelist_v3` | https://storage.googleapis.com/lee-lab_brain-and-nerve-cord-fly-connectome/compiled_data/banc_888/banc_888_edgelist_simple_v3.feather | CC BY 4.0 | 359,161,658 | `8c296e946f3c69a8c7222f30ad75fa8a98eeb189124fec6df829c9125f4be64b` | Streamed and hashed; BANC v888 v3 neuron-to-neuron edgelist. |
| `flywire_v783_compiled_synapses` | https://storage.googleapis.com/lee-lab_brain-and-nerve-cord-fly-connectome/compiled_data/fafb_783/fafb_783_synapses.parquet | CC BY 4.0 | 2,043,922,885 | `9cb571e07f5d5920dd1edcda3f8e9dd450a1c3ea82727303cd28457d012f2230` | Streamed and hashed 2026-12-22; FlyWire v783 harmonized per-synapse Parquet (Lee Lab `compiled_data/fafb_783/`). |
| `flywire_v783_skeletons` | https://zenodo.org/records/10877326/files/sk_lod1_783_healed_ds2.parquet?download=1 | CC BY 4.0 | 5,355,543,468 | `c83e95a672f466cead5c3bc3e295280a6003e6d63ec6c777e53603c056feb6a8` | Streamed 2026-12-22 (16-thread HTTP Range + sequential SHA-256); FlyWire v783 healed LOD1 skeletons. |

Dataset citations:

- MaleCNS v1.0: Berg S. et al. (2026) *Sexual dimorphism in the complete Drosophila male central nervous system connectome.* Cell 189(18):5504-5526.e15. doi:10.1016/j.cell.2026.08.015. CC BY 4.0 per https://male-cns.janelia.org/download/.
- BANC v888: Bates A.S. et al. (2026) *Distributed control circuits across a brain-and-cord connectome.* Nature. doi:10.1038/s41586-026-10735-w. Data CC BY 4.0 via Harvard Dataverse doi:10.7910/DVN/7WTH1N and the Lee Lab GCS bucket. The GCS bucket is mutable; the manifest SHA-256 pins the retrieved bytes.
- FlyWire v783 synapses: Dorkenwald S. et al. (2024) *Neuronal wiring diagram of an adult brain.* Nature 634:124-138. doi:10.1038/s41586-024-07558-y. Harmonized Parquet via the Lee Lab `compiled_data/fafb_783/` bucket; Zenodo 10676866 raw deposit also CC BY 4.0.
- FlyWire v783 skeletons: Schlegel P. et al. (2024) *Whole-brain annotation and multi-connectome cell typing of Drosophila.* Nature 634:139-152. doi:10.1038/s41586-024-07686-5; Zenodo 10877326 CC BY 4.0.

## Still unverified / not in the manifest

These were considered but no unverified hash was recorded:

- Canonical raw Zenodo 10676866 `flywire_synapses_783.feather` (9,492,998,242 bytes, CC BY 4.0): remains unlisted; the harmonized Lee Lab Parquet is verified above.
- MaleCNS `syn-points-male-cns-v1.0-minconf-0.5.feather` (13.06 GB, CC BY 4.0) and BANC v888 `banc_888_synapses_v3_enriched.parquet` (19.73 GB, CC BY 4.0).
- Shiu et al. raw simulation outputs, Edmond doi:10.17617/3.CZODIW (4.2 GB).
- FlyBody Figshare datasets, doi:10.25378/janelia.25309105.

## Engine dependencies

| Component | Version | License | Use |
|---|---|---|---|
| Python | 3.11+ (tested 3.15.2) | PSF | Core and tools. Core uses only the stdlib modules allowed in `core/manifest.json` plus `math` (platform libm). |
| `pyarrow` (optional) | 26.0.1 tested | Apache-2.0 | Parquet compile only; not a core dependency and not needed for the unit suite. |
| `git` (optional) | 2.56 tested | GPL-2.0 | Repo cloning in the bundle puller; tarball fallback exists if git is absent. |

## Artifacts produced

| Artifact | Input | Output | Ratio | SHA-256 |
|---|---|---|---:|---|
| `artifacts/compiled/flywire_v783_n20000/` (20k neurons) | 104,270,629 bytes | 2,787,075 bytes | 37.41x | `artifact.json`: `1f7053dcb0ee33b9043747150c98d4b024fa1bdfee651157f0ad79d4b6064995` |
| `artifacts/demo.evt` (Phase 1 headless) | config + seed | 12,337 bytes | — | `eca559b96c48a8d74863e4b00404a61703d7eaab021431fa162bd481cdd0624e` |

Artifacts under `artifacts/` are ignored by git except `.gitignore` and `README.md`. Release-sized artifacts are uploaded by CI; they are not committed.
