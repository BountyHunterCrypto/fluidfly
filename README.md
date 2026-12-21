# FLUIDFLY

**A deterministic, headless simulation engine where a transport fabric is governed by incompressible Navier–Stokes, agents are Lagrangian tracers steered by a real insect connectome, and commands travel as advected scalars rather than addressed packets.**

The engine knows nothing about how it is displayed. Every consumer arrives through an adapter.

> **Current gate: Gate 2 complete (field layer).** The pure-Python core builds a deterministic D3Q19 BGK lattice-Boltzmann field with hard invariants, Jacobi pressure sweeps, Q-criterion rendezvous events, and a bounded viscosity-degradation ramp. The data plane (verified resumable fetch + deterministic CSR compiler), cross-platform core-bundle puller, CI workflows, and docs are in place. Gate 3 (tracers, connectome backends, coupling, reward) is next. See [docs/GATE_REPORT.md](docs/GATE_REPORT.md).

---

## 60-second quickstart

Requirements: Python 3.11+ (tested 3.15), git. No third-party packages are needed for the core or tests. `pyarrow` is optional and only needed to compile the FlyWire Parquet.

```bash
git clone https://github.com/BountyHunterCrypto/fluidfly.git
cd fluidfly

# 1. Run every local gate: purity, 70 unit tests, determinism demo, params docs, size.
python scripts/ff.py test
#    or: python tools/ci.py && python scripts/size.py

# 2. Deterministic rest-grid twin run (seed 42, 1000 ticks, byte-identical logs/state).
python scripts/ff.py demo

# 3. Pull the verified core data bundle into ./bundle (gitignored, ~1.77 GB with repos).
python scripts/ff.py bundle --profile core

# 4. Compile a deterministic 20k-neuron FlyWire CSR shard (~2.8 MB, 37.4x smaller).
python scripts/ff.py compile --subset 20000
```

On macOS/Linux you can use `make test`, `make demo`, `make bundle`, `make compile`, `make size`, `make clean-local`.

### Pull the core bundle on any OS

```powershell
# Windows PowerShell
powershell -ExecutionPolicy Bypass -File scripts\pull_core_bundle.ps1 --profile core
```

```sh
# macOS / Linux
sh scripts/pull_core_bundle.sh --profile core
```

```bash
# Directly, everywhere Python 3.9+ exists
python scripts/pull_core_bundle.py --profile core
```

Profiles: `minimal` (Eon brain table + neuron list, ~104 MB), `core` (adds canonical FlyWire connections, root IDs, annotations, Eon + Shiu repos), `full` (core + body/vision/control repos), `repos` (repos only). Every file is SHA-256 verified against `data/manifest.yaml`; partial downloads resume; logs go to `logs/bundle-pull-*.log`.

---

## What is in the box

| Layer | Path | Contract |
|---|---|---|
| Core | `core/` | Pure deterministic simulation. Allowed imports are listed in `core/manifest.json`: stdlib + `math` (libm) only. No renderer, HTTP, terminal, plugins, ambient clock, or OS entropy. |
| Params | `params/fluidfly-1.0.json` | Versioned schema v2. Every simulation constant lives here. Strict validation + forward migration. |
| Tools | `tools/` | Developer/CI entry points outside core: AST purity gate, local CI, Gate 1 determinism demo. |
| Tests | `tests/` | Standard-library `unittest` suite: RNG, config/migration, event log, purity, empty-grid determinism, D3Q19 field, invariants, Q-criterion, pressure, degradation, plus data-plane tests. |
| Data plane | `data/` | `manifest.yaml` single source of truth; `fetch.py` verified resume; `compile.py` deterministic CSR. |
| Bundle puller | `scripts/pull_core_bundle.py` (+ `.ps1`, `.sh`) | Cross-platform, stdlib-only, verified, resumable. |
| Notebooks | `notebooks/` | `00_compile.ipynb` streams/compiles/prunes in Colab; `10_baseline.ipynb` runs the gate. |
| CI | `.github/workflows/` | `ci.yml` matrix; `pr.yml` gate; `nightly.yml` real-data job; `verify.yml` weekly hash drift check. |
| Plugins | `plugins/` | Empty by contract at this gate; core boots with the directory absent. |

The one rule, enforced by `tools/check_core_purity.py` (AST scan + `core/manifest.json`) and CI:

```
adapters/*  ->  ports/  ->  core/
```

Core never imports adapters, ports, plugins, display, network, wall-clock, or randomness libraries. Ports and the four non-headless adapters are Gate 5; no placeholder crates or fake ports are committed.

---

## Gate status

### Gate 1 — skeleton, config, RNG, determinism

- Pure core package with module contracts in `core/*/README.md`.
- Versioned config schema v2 (`params/fluidfly-1.0.json`), strict typed errors, v0/v1 -> v2 migration.
- Partitioned RNG streams (PCG64) derived from the master seed; `math`-based deterministic Gaussian.
- Canonical event log (`fluidfly-eventlog-v1`) with SHA-256.
- Empty-grid twin runs produce byte-identical event logs and state hashes.
- Purity gate and local CI.

### Gate 2 — field layer

- **D3Q19 LBM with BGK collision** and periodic streaming: `f_i(x+c_i,t+1) = f_i - (f_i - f_i^eq)/tau + F_i` (optional Guo forcing).
- **Viscosity:** `nu_lat = cs^2 (tau - 0.5)` with `cs^2 = 1/3`; physical conversion `nu_m2_s = nu_lat dx^2 / dt`.
- **Hard invariants per tick:** CFL (`max|u_lat| <= 1`), diffusion number (`D dt / dx^2 <= 1/6`), relative mass drift. Violations raise typed errors (`CFLViolation`, `DiffusionNumberViolation`, `MassDriftViolation`, `TauViolation`); never warnings.
- **Diagnostics:** vorticity, Q-criterion `Q = 0.5(||Omega||^2 - ||S||^2)` in physical s^-2, local-maximum Q cores above threshold published as `rendezvous` events on the bus.
- **Pressure:** 3D periodic Jacobi pressure sweeps solving `laplacian(p) = -rho div((u.grad)u)` with residual reported per tick.
- **Degradation:** bounded viscosity ramp (`set_tau` / `ramp_tau`); clamps are logged, never silent. With zero forcing the flow coasts to dispersal while mass stays conserved.
- **Forcing:** Guo forcing conserves mass and changes the flow.
- **Gate 1 demo:** seed 42, 1000 ticks, 1101 events, 162,231 event bytes, event-log SHA-256 `22f56e425b7d032a1128d3b4d2aa01a4067adb300705d4e1d5f5ebf79565297d`; twin run byte-identical; ~170 ticks/sec on the development workstation (pure Python, debug/interpreted).

### Test result (this checkout)

```text
python tools/check_core_purity.py   -> core purity: OK (18 files scanned, zero forbidden imports)
python -m unittest discover -s tests -> Ran 70 tests ... OK
python tools/gate1_demo.py          -> GATE 1 OK: determinism proof passed
python scripts/gen_params_doc.py --check -> PARAMETERS.md is up to date
python scripts/size.py              -> SIZE PASS: all ceilings green
```

`docs/GATE_REPORT.md` has the gate report; `docs/WORKLOG.md` has the chronological work log; `docs/PARAMETERS.md` is generated from the JSON parameter file.

---

## Core bundle (pulled here)

`bundle/` is generated and gitignored. Current `core` profile contents:

| Artifact | Bytes | Source | License |
|---|---:|---|---|
| `flywire/2025_Connectivity_783.parquet` | 100,804,642 | Eon `fly-brain` (identical to Shiu v783 table) | CC BY 4.0 data / GPL-2.0 code |
| `flywire/2025_Completeness_783.csv` | 3,465,987 | Eon `fly-brain` | CC BY 4.0 |
| `flywire/Completeness_783.csv` | 3,327,347 | Shiu et al. | MIT |
| `flywire/proofread_connections_783.feather` | 852,022,274 | Zenodo 10676866 | CC BY 4.0 |
| `flywire/proofread_root_ids_783.npy` | 1,114,168 | Zenodo 10676866 | CC BY 4.0 |
| `flywire/Supplemental_file1_neuron_annotations.tsv` | 31,720,298 | `flyconnectome/flywire_annotations` | CC BY 4.0 |
| `repos/eon-fly-brain/` | git clone | `eonsystemspbc/fly-brain` @ `72b04ce` | GPL-2.0-or-later |
| `repos/shiu-drosophila-brain-model/` | git clone | `philshiu/Drosophila_brain_model` @ `91bdd1e` | MIT |

Total core bundle: **1,765,616,707 bytes (1.77 GB)** including repo git metadata; raw file payload is **992,454,716 bytes (992.5 MB)**. `bundle/BUNDLE_MANIFEST.json` records every file, hash, repo commit, and the manifest hash. `bundle/` is scratch: `python scripts/clean_local.py` removes it; `--keep-bundle` preserves it.

The full FlyWire synapse table (9.5 GB), skeletons (5.4 GB), MaleCNS v1.0, and BANC v888 are **not** in the Gate 2 core profile. They are planned Gate 6 sources and are never committed. See [DATA.md](DATA.md).

---

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — layer diagram, module contracts, determinism rules, gate plan.
- [DATA.md](DATA.md) — data tiers, manifest schema, storage law, bundle profiles.
- [COSTS.md](COSTS.md) — free-tier limits for Colab, Kaggle, Drive, Actions, LFS.
- [PROVENANCE.md](PROVENANCE.md) — per-file source URL, license, retrieval date, SHA-256, handling.
- [BENCH.md](BENCH.md) — benchmark log.
- [CONTRIBUTING.md](CONTRIBUTING.md) — DCO, local checks, PR rules.
- [SECURITY.md](SECURITY.md) — disclosure placeholder.
- [CHANGELOG.md](CHANGELOG.md) — release history.
- [docs/GATE_REPORT.md](docs/GATE_REPORT.md) — current gate report.
- [docs/WORKLOG.md](docs/WORKLOG.md) — chronological work log.
- [docs/PARAMETERS.md](docs/PARAMETERS.md) — generated parameter reference.

## License

Engine code: Apache-2.0 (SPDX headers in every source file). Specifications and docs: CC0-1.0 where noted. Data keeps its upstream license. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
