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

## Planned Gate 6 sources (not in the current manifest yet)

These are documented now so nobody assumes they are already verified or pulled. Each will be added to `data/manifest.yaml` only after its SHA-256 is computed and verified.

- MaleCNS v1.0 (CC BY 4.0), https://male-cns.janelia.org/download/ — weights, annotations, neurotransmitters, synapse points, skeletons, Neo4j.
- BANC v888 (CC BY 4.0), https://doi.org/10.7910/DVN/7WTH1N — edgelists, meta, synapse tables, skeletons, meshes.
- FlyWire v783 `flywire_synapses_783.feather` (9.5 GB, CC BY 4.0) and `sk_lod1_783_healed_ds2.parquet` (5.4 GB, CC BY 4.0).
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
