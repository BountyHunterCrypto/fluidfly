# COSTS.md — free-tier limits stated plainly

Nobody should discover these by hitting them. Limits change; re-check the provider pages before a large run.

## GitHub

| Resource | Limit | What it means for FLUIDFLY |
|---|---|---|
| Public repo Actions minutes | Unlimited (standard runners) | Keep the repo public; PR gate is fast and free. |
| Actions job wall clock | 6 hours per job | Nightly is short. Any long compile checkpoints and resumes in a later run. |
| GitHub Release asset | 2 GB per file | A 20k-neuron shard is ~2.8 MB; fine. Full FlyWire is not a Release asset. |
| Git LFS | Storage/bandwidth quotas apply; repo budget 900 MB | LFS is only for 5–40 MB files and is not a data store. |
| Repo size | Keep under 200 MB committed | CI checks; `target/`, `bundle/`, `logs/`, `artifacts/` are ignored. |

## Google Drive

| Resource | Limit | What it means |
|---|---|---|
| Upload | 750 GB per day per user/service account | Compile jobs chunk uploads and back off on 403 quota errors; do not tight-retry. |
| Hotlinking / CDN | Not a CDN; large-file hotlinking is rate-limited | Never serve datasets from Drive to users. Compile in the cloud instead. |
| Service account scope | Drive only, single folder (`fluidfly-scratch`) | The JSON lives in Actions secrets as `GDRIVE_SA`; never commit it. Use rclone remote `gdrive:` from that service account, not a personal OAuth token. |

## Google Colab (free tier)

| Resource | Limit | What it means |
|---|---|---|
| Idle disconnect | Roughly 90 minutes idle; runtime can be reclaimed | Notebooks checkpoint to Drive every ~10 minutes; a disconnect costs minutes, not hours. |
| Disk | Ephemeral, typically ~100 GB | Enough for the core bundle and a 20k shard; raw cache is deleted before exit. |
| RAM | Shared/variable | Compile one shard at a time; do not load the 9.5 GB synapse table into memory. |
| GPU | Not guaranteed | The compile job is CPU-only. |

## Kaggle

| Resource | Limit | What it means |
|---|---|---|
| GPU | ~30 GPU-hours per week (quota varies) | Fallback when Colab disconnects too often; not needed for Gates 1–2. |
| Dataset mount | ~20 GB per dataset / mountable read-only | Better bulk tier than Drive for large derived artifacts. |
| Public datasets | Public by default | Every upload must record CC BY attribution and the source DOI in its description. |
| Notebook runtime | ~9–12 hours (varies) | Checkpoint and resume; same notebook with `--backend kaggle` selects `/kaggle/input`. |

## Local workstation

| Resource | Limit | What it means |
|---|---|---|
| Local disk assumption | Under 20 GB free in the brief | Nothing heavy lands locally; `bundle/` is opt-in scratch and removed by `clean_local.py`. |
| Gate 2 core bundle | 1.77 GB including repos (992.5 MB raw files) | Fits, but it is still scratch. |
| Python bytecode cache | `__pycache__/` is small | Ignored by git; `clean_local.py` removes it. |

## What is deliberately not free

- There is no hosted API for FLUIDFLY. No keys, no telemetry.
- Raw source tables are not redistributed. You stream them from the upstream sources under their licenses.
- The `eon-bridge` backend runs GPL-2.0 code in a subprocess; that is a licensing boundary, not a cost.
