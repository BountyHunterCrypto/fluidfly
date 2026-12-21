# Contributing to FLUIDFLY

## Ground rules

1. **The one rule:** `core/` may import only the stdlib modules listed in `core/manifest.json` plus `math` (libm) and `core.*`. `python tools/check_core_purity.py` must pass.
2. **No stubs, no placeholders, no pseudocode.** Ship working, tested, documented code.
3. **Determinism is the product.** Same seed + same input tape => byte-identical event log and state hash. No ambient clock, no global mutable state, no OS entropy in simulation paths.
4. **Every constant lives in `params/fluidfly-1.0.json`.** Unknown keys are errors. Update `docs/PARAMETERS.md` with `python scripts/gen_params_doc.py`.
5. **Fail loud at boundaries.** Typed errors, no silent clamps; clamps are logged as events.
6. **Never commit raw data or secrets.** `bundle/`, `target/`, `logs/*`, and `artifacts/*` are ignored. Run `python scripts/size.py` before opening a PR.

## Developer Certificate of Origin (DCO)

Every commit must be signed off:

```text
Signed-off-by: Your Name <you@example.com>
```

Use `git commit -s` to add the trailer. By signing off you certify the DCO 1.1 (https://developercertificate.org/). Contributions are accepted under Apache-2.0; specs/docs under CC0-1.0 where marked.

## Local checks

```bash
python scripts/ff.py test       # purity + 70 unit tests + gate1 demo + params doc + size
python scripts/ff.py demo       # deterministic rest-grid twin run
python scripts/ff.py size       # storage ceilings
python scripts/ff.py clean-local
```

Pull requests run **no data downloads** and must finish under 8 minutes. Nightly runs real data; weekly verifies manifest hashes.

## Adding an adapter (Gate 5+)

1. Implement the port protocols in `ports/` and pass the conformance kit. Do not edit core.
2. Depend on ports and core public types only.
3. Add a README stating what the adapter does and what it must never do.
4. Add a smoke test. No network in PR tests.

## Adding a data source

1. Compute the SHA-256 and byte size from the actual bytes.
2. Add a `files` or `repos` entry to `data/manifest.yaml` with `license`, `tier`, `consumers`, and `profiles`.
3. Record provenance in `PROVENANCE.md` and license/attribution in `NOTICE`.
4. Never commit the file. Test `python data/fetch.py --hash-only --id <id>`.
5. If the source is CC BY-NC, mark it and keep it out of `--commercial` builds.

## Code style

- Python 3.11+; type hints on public functions; standard library first.
- No mandatory third-party dependency outside `pyarrow` for Parquet compile (optional).
- Every module README states its contract and what it must never do.
- Every source file starts with an SPDX header.
