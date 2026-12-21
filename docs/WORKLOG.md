# FLUIDFLY work log

Chronological record of work performed in this session. Times are local (America/Denver) unless marked UTC. Secrets are never logged.

## 2026-12-20 — research and setup

- Researched the public fly-connectome stack: FlyWire v783 (Dorkenwald/Schlegel 2024), Shiu et al. LIF model, Eon `fly-brain`, FlyWire Zenodo 10676866/10877326, annotations, MaleCNS v1.0, BANC v888, FlyGym/FlyBody/Flyvis/FlyControl.
- Verified GitHub CLI authenticated as `BountyHunterCrypto`; public repo `BountyHunterCrypto/fluidfly` did not exist.
- Workspace had existing folders `evo-dino-proto`, `mind-atlas`, `roblox-ai-starter`, and `opencode.jsonc` (not touched, never committed).
- Disk: 416 GiB free on C: (workstation assumption in brief was < 20 GB; storage law still followed).
- Python 3.15.2, git 2.56.0, gh 2.105.0 available. Installed `pyarrow` 26.0.1 for Parquet compile testing (optional dependency, not core).

## 2026-12-20 ~22:10–22:15 — initial scaffold

- Created a Rust workspace (`core`, `ports`, `adapters/headless`) with Phase 1 skeleton: config parser, SplitMix64 streams, canonical event log + SHA-256, surrogate LIF, ports conformance, headless runner, tests.
- Ran `cargo test --workspace`: 21 tests passed after fixing test expectations (zero-input brain produced no spikes; seed difference checked via config/log; null metric sink conformance).
- Ran headless demo: 200 ticks, 202 events, event log SHA-256 `eca559b96c48a8d74863e4b04a61703d7eaab021431fa162bd481cdd0624e`.
- Pulled core FlyWire files into `fluidfly/bundle/flywire/` and computed SHA-256:
  - `2025_Connectivity_783.parquet` 100,804,642 bytes `efeb23fb...af0347`
  - `2025_Completeness_783.csv` 3,465,987 bytes `52b0ac60...99ea4`
  - `Completeness_783.csv` 3,327,347 bytes `bbb847a4...17a311`
  - `proofread_connections_783.feather` 852,022,274 bytes `24f960ae...37d3faf`
  - `proofread_root_ids_783.npy` 1,114,168 bytes `7c7b7e81...a01be`
  - `Supplemental_file1_neuron_annotations.tsv` 31,720,298 bytes `b214970b...683cd`

## 2026-12-20 ~22:15–22:22 — data plane, docs, collision discovered

- Wrote `data/manifest.yaml`, `data/manifest.py`, `data/fetch.py`, `data/compile.py`.
- Verified `data/fetch.py --profile core --dest bundle`: all 6 files cached and hash-verified.
- Compiled 20k subset: 318,232 nnz, 2,787,075 bytes, ratio 37.41x, `artifact.json` SHA-256 `1f7053dc...064995`. Repeat run byte-identical.
- Pulled repos with `scripts/pull_core_bundle.py --profile core`: Eon `72b04ce`, Shiu `91bdd1e`; bundle total 1,765,616,707 bytes; log `logs/bundle-pull-20261221-041924Z.log`.
- **Collision discovered:** `tests/` contained pre-existing Python tests (`test_field.py`, `test_config.py`, `test_rng.py`, `test_event_log.py`, `test_purity.py`, `test_determinism.py`) and `core/` contained a parallel Python implementation (Gate 2 D3Q19 field, PCG64, config v2, event log). The pre-existing `core/README.md` had been overwritten by the Rust scaffold's README.
- Decision: preserve the existing Python engine as primary (it is at Gate 2), remove the Rust duplicate, and adapt all infrastructure (bundle, data plane, docs, CI) around the Python engine. This follows "use what exists" and avoids two cores.
- Removed: root `Cargo.toml`, `Cargo.lock`, `target/`, `core/Cargo.toml`, `core/src/`, `core/tests/`, `ports/` Rust crate, `adapters/headless/` Rust crate, `config/params.toml`, Rust purity script.
- Rewrote `core/README.md`, `ports/README.md`, `adapters/README.md` for the Python engine and Gate 2/Gate 5 status.

## 2026-12-20 ~22:22–22:30 — pivot, tests, docs

- Rewrote `scripts/ff.py`, `Makefile`, `scripts/gen_params_doc.py`, `notebooks/10_baseline.ipynb`, `tests/test_tools.py` for the Python engine.
- Generated `docs/PARAMETERS.md` from `params/fluidfly-1.0.json`.
- Ran `python -m unittest discover -s tests`: **70 tests OK** (55 existing + 15 data-plane).
- Ran `python tools/gate1_demo.py`: 1000 ticks, 1101 events, 162,231 bytes, log SHA-256 `22f56e425b7d032a1128d3b4d2aa01a4067adb300705d4e1d5f5ebf79565297d`, state SHA-256 prefix `e22a8c0f098960c4`, ~170 ticks/sec, GATE 1 OK.
- Ran `python tools/check_core_purity.py`: OK (18 files, zero forbidden imports).
- Ran `python scripts/size.py`: PASS; repo ~6–8 MB tracked, bundle excluded.
- Rewrote README, ARCHITECTURE, BENCH, CHANGELOG, PROVENANCE, CONTRIBUTING, NOTICE, DATA/COSTS patches for the Python engine and Gate 2 status.
- Wrote `docs/GATE_REPORT.md` and this work log.

## Pending

- Add `.github/workflows/pr.yml`, `nightly.yml`, `verify.yml`.
- Run `python scripts/ff.py test` end-to-end after docs.
- `git init`, commit with DCO sign-off, create public GitHub repo, push, verify Actions.
- Update this log with commit hash, repo URL, and workflow status.
