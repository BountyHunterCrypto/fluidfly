<!-- SPDX-License-Identifier: CC0-1.0 -->
# Pending external sign-offs and how to close them

Everything in FLUIDFLY that can be verified by code or CI is automated. The
items below need a person or account outside the codebase. Each entry lists the
exact evidence to record in `GATE_STATUS.md` and the gate it closes.

## 1. A7 - independent fifth-adapter sign-off

- **Who:** a person who has not read `core/` source.
- **Do:** follow `docs/ADAPTERS.md` only, add a sixth adapter (or verify the
  worked fifth adapter `adapters/notebook`), run the conformance kit and a
  5-tick smoke run, and record:
  - name/handle and date,
  - commands run and their output,
  - any place the docs were insufficient (fix `docs/ADAPTERS.md` if needed).
- **Evidence to paste into `GATE_STATUS.md` row A7:** signer, date, adapter
  path, conformance result.
- **Current status:** `docs/ADAPTERS.md`, `adapters/notebook`, and
  `tests/test_adapters.py` exist; independent signer pending.

## 2. S10 - observed weekly manifest verification run

- **Do:** run `gh workflow run verify.yml --repo BountyHunterCrypto/fluidfly`
  (or wait for the Monday 04:00 UTC schedule) on a network that can stream the
  ~1.7 GB `core` profile; confirm the job is green and record the run id.
- **Drift test:** if desired, verify locally that `data/fetch.py --hash-only`
  exits 2 on a hash mismatch and 3 on a transport failure
  (`tests/test_fetch.py::test_cli_exit_codes_distinguish_drift_from_transport`);
  `verify.yml` opens the drift issue only on exit 2.
- **Current status:** workflow authored and drift filter tested; full stream
  not observed on this throttled host.

## 3. S11 - service account scoped to one folder

- **Do:** create the release/data service account used by any cloud jobs,
  scope it to the single `fluidfly` data folder/bucket, store credentials
  outside the repo (never in the tree), and record the account name + scope
  (not the secret) in `GATE_STATUS.md`.
- **Current status:** no credentials in tree (`.gitignore` excludes keys);
  no service account exists yet to scope.

## 4. Q5 - six workflows green for five consecutive runs

- **Do:** the six workflows now are `ci`, `pr`, `nightly`, `verify`, `docs`,
  `release`. Push five consecutive commits to `main` and dispatch
  `nightly`/`verify` (or wait for schedules) for each; record the 5 run ids per
  workflow. `release` runs on `v*` tags or manual dispatch. Check progress with
  `python tools/workflow_audit.py` (exit 0 only when all six have 5 consecutive
  green completed main runs).
- **Current status:** `ci` (3x3 matrix), `pr` (all jobs), `docs`, and
  `release` (tag `v0.6.3`) observed green; `nightly` observed green earlier;
  `verify` not yet observed; five consecutive runs of all six not yet
  collected.

## 5. Z2 - fresh-reader clean-machine quickstart

- **Do:** a new person clones the repo on a clean machine, follows the README
  "60-second quickstart", and reports wall time and any friction. The automated
  clean-clone equivalent already passes:
  - temp dir, `git clone --depth 1`, commit `d2c7171`, Python 3.15.2:
  - `python scripts/ff.py test` exit 0,
  - `python scripts/ff.py binary`, `python dist/fluidfly.pyz version`,
    `python dist/fluidfly.pyz demo --ticks 5` exit 0,
  - `python -m adapters headless --ticks 20 --quiet`,
    `python -m adapters notebook --ticks 10`, `python -m adapters game --ticks 20 --seed 7` exit 0.
- **Evidence to paste into `GATE_STATUS.md` row Z2:** reader name, date, OS,
  Python version, commands, wall time.

## 6. Z5 / Z6 - already satisfied

- **Z5:** README explicitly marks MSI/PKG/DEB installers as experimental;
  release `v0.6.3` publishes Linux/Windows/macOS native executables built and
  smoke-tested by `release.yml`.
- **Z6:** `CHANGELOG.md` covers 0.1.0 through 0.6.3; annotated tag `v0.6.3`
  and GitHub release assets exist.

## 7. Full CNS FlyWire synapse/skeleton tables (optional data completeness)

- **Do:** on an unthrottled connection, stream and verify
  `flywire_synapses_783.feather` (9.49 GB), `fafb_783_synapses.parquet`
  (2.04 GB), `sk_lod1_783_healed_ds2.parquet` (5.36 GB), then add manifest
  entries with the true license, SHA-256, size, and retrieval date. Never add
  an unverified hash.
- **Current status:** MaleCNS v1.0 and BANC v888 are complete, verified, and
  compiled end to end (`docs/FULL_PROFILE_RUN.md`); FlyWire synapse/skeleton
  tables remain unlisted.
