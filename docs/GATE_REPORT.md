# FLUIDFLY gate report — Gate 2 complete + infrastructure

Date: 2026-12-20 (America/Denver) / 2026-12-21 UTC
Repository: https://github.com/BountyHunterCrypto/fluidfly
Branch: `main`

## What shipped

### Engine (pure Python core)

- `core/math/rng.py` — partitioned PCG64 RNG streams, deterministic `math`-based Gaussian, state snapshot/round-trip, locked test vectors.
- `core/config/schema.py` — schema v2, strict typed validation, v0/v1 -> v2 migration, no silent clamps.
- `core/record/event_log.py` — canonical `fluidfly-eventlog-v1` log with SHA-256 and byte round-trip.
- `core/field/{grid,lbm,invariants}.py` — D3Q19 BGK LBM, periodic streaming, Guo forcing, CFL/diffusion/mass invariants, vorticity/Q-criterion, local-maximum Q cores, 3D periodic Jacobi pressure with residual, viscosity ramp.
- `core/sim/{engine,bus}.py` — deterministic tick engine, event bus, diagnostics, state dict and state hash.
- `core/brain`, `core/agents`, `core/coupling`, `core/scalar` — documented Gate 3 packages, not implemented yet.

### Infrastructure (this work)

- `data/manifest.yaml` — 6 verified FlyWire v783 files + 6 code repos, single source of truth.
- `data/manifest.py` — validator + stdlib fallback YAML parser (matches PyYAML on the manifest).
- `data/fetch.py` — SHA-256 verified, resumable Range download, retry/backoff, typed errors, `--hash-only`/`--verify-all` streaming verification.
- `data/compile.py` — deterministic FlyWire v783 -> CSR float32 compiler with per-postsynaptic fan-in normalization, induced shards, content-addressed checksums, 20x ratio gate.
- `scripts/pull_core_bundle.py` + `.ps1` + `.sh` — cross-platform, stdlib-only bundle puller; logs every run; writes `bundle/BUNDLE_MANIFEST.json`.
- `scripts/ff.py`, `Makefile`, `scripts/size.py`, `scripts/clean_local.py`, `scripts/gen_params_doc.py`, `scripts/size.sh`.
- `notebooks/00_compile.ipynb`, `notebooks/10_baseline.ipynb`.
- `.github/workflows/pr.yml`, `nightly.yml`, `verify.yml` (alongside the existing `ci.yml` matrix).
- Docs: `README.md`, `ARCHITECTURE.md`, `DATA.md`, `COSTS.md`, `PROVENANCE.md`, `BENCH.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `NOTICE`, `LICENSE`, `docs/PARAMETERS.md`, `docs/WORKLOG.md`, this report.
- Tests added: `tests/test_manifest.py` (5), `tests/test_fetch.py` (5), `tests/test_compile.py` (1), `tests/test_tools.py` (4) = 15 new tests; total suite 70.

### Local core bundle pulled

`bundle/` (gitignored) now contains the verified core profile:

- 6 FlyWire v783 files: 992,454,716 bytes (992.5 MB).
- `repos/eon-fly-brain` @ `72b04ce` (GPL-2.0-or-later) and `repos/shiu-drosophila-brain-model` @ `91bdd1e` (MIT).
- Total bundle including git metadata: **1,765,616,707 bytes (1.77 GB)**.
- Pull time: 48.7 s (repos cloned; files were already verified from cache). Re-run downloads 0 bytes and verifies every hash.
- Log: `logs/bundle-pull-20261221-041924Z.log`.

## Test output

```text
$ python tools/check_core_purity.py
core purity: OK (18 files scanned, zero forbidden imports)

$ python -m unittest discover -s tests
Ran 70 tests in 16.810s
OK

$ python tools/gate1_demo.py
FLUIDFLY determinism demo (rest LBM grid, seed 42, 1000 ticks)
  event bytes:        162231
  events:             1101
  log sha256 (run a): 22f56e425b7d032a1128d3b4d2aa01a4067adb300705d4e1d5f5ebf79565297d
  log sha256 (run b): 22f56e425b7d032a1128d3b4d2aa01a4067adb300705d4e1d5f5ebf79565297d
  state sha256 (a/b): e22a8c0f098960c4 / e22a8c0f098960c4
  byte-identical log: True
  identical state:    True
  identical log hash: True
  timing:             run a 5.5443s, run b 5.8758s
  throughput:         170 ticks/sec
GATE 1 OK: determinism proof passed

$ python scripts/gen_params_doc.py --check
PARAMETERS.md is up to date

$ python scripts/size.py
SIZE PASS: all ceilings green
```

## Compile result

```text
$ python data/compile.py --subset 20000 --out artifacts/compiled/flywire_v783_n20000
shard 00000: neurons=20000 nnz=318232 output=2,787,075 bytes ratio=37.43x sha256=0fafa660e45b05b02b33be4ae84a91957b45f8af4ff715a532a31bfa0d61f0bc
input_bytes=104,270,629 output_bytes=2,787,075 ratio=37.41x
artifact_json_sha256=1f7053dcb0ee33b9043747150c98d4b024fa1bdfee651157f0ad79d4b6064995
```

Repeat run to a second directory produced the same `artifact.json` SHA-256 and byte-identical arrays. Artifacts are gitignored.

## GitHub CI verification (post-push)

| Run | Result | Notes |
|---|---|---|
| `pr` run 50729435201 | **success** in 22 s | Purity, 70 tests, gate 1 demo, params docs, size. |
| `ci` matrix run 50729435230 | **success** in 42 s | Existing Python matrix workflow. |
| `nightly` run 50729542709 | **success** in 7m26s | Streamed core bundle (992,454,716 bytes), ran demo, pruned cache, uploaded `nightly-report.json` (778 bytes) to release `nightly`. |
| Weekly `verify` | authored | Not manually dispatched; single-file `--hash-only` streaming verified locally. |

Release asset: https://github.com/BountyHunterCrypto/fluidfly/releases/download/nightly/nightly-report.json

## Byte budget at gates

| Gate | Budget | Actual | Status |
|---|---|---|---|
| Repo tracked files | <= 200 MB | ~6–8 MB | PASS |
| Largest committed file | <= 5 MB | `data/manifest.yaml` / docs, well under 1 MB | PASS |
| LFS | <= 900 MB | 0 bytes (not used) | PASS |
| Release asset | <= 2 GB/file | none uploaded yet | PASS |
| Core bundle (local scratch, gitignored) | <= 20 GB local assumption | 1.77 GB including repos | PASS |
| Compile output per 20k shard | <= 10 MB, >= 20x smaller | 2.79 MB, 37.4x | PASS |
| Raw source tables in git/Drive/Kaggle | zero | zero | PASS |

## Open questions

1. **Performance floor:** pure Python runs the 6×6×6 rest-grid demo at ~170 ticks/sec. The 1,000,000 tracer-steps/sec single-core floor will need an optimized backend (C extension, Cython, or vectorized compiled kernel) at Gate 6. This is a known risk, not hidden.
2. **Nightly/verify workflows:** nightly is observed green on GitHub Actions (run 50729542709) and the release asset exists. Weekly `verify.yml` is authored but not manually dispatched; its single-file streaming path was verified locally. First scheduled run will confirm issue-creation permissions.
3. **Gate 3 backend choice:** `shiu` vendoring vs subprocess boundary for Eon GPL-2.0; plan is to vendor only MIT Shiu code and keep Eon behind a subprocess as specified.
4. **Full CNS manifest entries:** MaleCNS v1.0 and BANC v888 are not yet in the manifest because their SHA-256 values have not been computed and verified. They are documented in PROVENANCE/DATA as Gate 6 additions.

## Risks

- **Scope:** Gate 2 is a strong deterministic field layer, but brain, agents, coupling, replay, ports, adapters, plugins, and baselines are still ahead. The repo does not claim they exist.
- **Python performance:** may force an architecture decision at Gate 6; keep core pure and put acceleration behind an optional backend.
- **Upstream data drift:** Zenodo/GCS/FlyWire URLs and hashes can change; weekly verify opens an issue on drift.
- **License:** FlyWire portal data is generally CC BY-NC 4.0 while the v783 Zenodo records are CC BY 4.0; commercial mode must refuse non-commercial sources.
- **Concurrent work:** the workspace contained an existing Gate 1/2 Python implementation when infrastructure work began. It was preserved as the primary engine; an earlier Rust scaffold was removed to avoid two cores. See `docs/WORKLOG.md`.

## Next gate (Gate 3)

- Tracers with advection/diffusion using the `agents` stream.
- `NeuralSubstrate` protocol with `surrogate`, `shiu`, `full-cns`, `eon-bridge` backends.
- Coupling, reward from delivery outcome, TD with eligibility traces, optional non-biological plasticity off by default.
- Four-controller benchmark table with all baselines.
