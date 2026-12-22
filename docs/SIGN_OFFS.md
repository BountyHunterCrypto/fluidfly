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

## 2. S10 - observed manifest verification runs (done)

- Observed green on 5 consecutive `workflow_dispatch` runs on `main` at
  `edc92ef` (runs 50924475152, 50924479462, 50924483816, 50924487318,
  50924491461). Drift-only issue logic is covered by
  `tests/test_fetch.py::test_cli_exit_codes_distinguish_drift_from_transport`
  (exit 2 integrity vs exit 3 transport). The Monday 04:00 UTC schedule will
  continue running weekly.

## 3. S11 - service account scoped to one folder

- **Do:** create the release/data service account used by any cloud jobs,
  scope it to the single `fluidfly` data folder/bucket, store credentials
  outside the repo (never in the tree), and record the account name + scope
  (not the secret) in `GATE_STATUS.md`.
- **Current status:** no credentials in tree (`.gitignore` excludes keys);
  no service account exists yet to scope.

## 4. Q5 - six workflows green for five consecutive runs (done)

- `python tools/workflow_audit.py` exits 0: the last 5 completed main runs of
  `ci`, `pr`, `nightly`, `verify`, `docs`, and `release` are all `success`.
- Evidence: `nightly` x5 and `verify` x5 dispatched on `main` at `edc92ef`;
  `release` builds Ubuntu/Windows on main pushes and dispatches (macOS on
  release tags); `ci`/`pr` macOS runner cancellations were rerun to green.
- Check again any time with `python tools/workflow_audit.py`.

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

- **Done 2026-12-22:** the FlyWire v783 harmonized synapse Parquet
  (`fafb_783_synapses.parquet`, 2.04 GB, Lee Lab `compiled_data/fafb_783/`) and
  the FlyWire v783 skeleton table (`sk_lod1_783_healed_ds2.parquet`, 5.36 GB,
  Zenodo 10877326) were fully streamed, SHA-256 verified, and added to
  `data/manifest.yaml` under the `full` profile.
- **Still optional:** the canonical raw Zenodo `flywire_synapses_783.feather`
  (9.49 GB), MaleCNS `syn-points` (13.06 GB), and BANC v888
  `synapses_v3_enriched.parquet` (19.73 GB) remain unlisted; add them the same
  way (true license, SHA-256, size, retrieval date) only after a complete
  verified stream. Never add an unverified hash.
- **Current status:** MaleCNS v1.0 and BANC v888 are complete, verified, and
  compiled end to end (`docs/FULL_PROFILE_RUN.md`); the two FlyWire tables are
  verified in the manifest but not yet compiled.
