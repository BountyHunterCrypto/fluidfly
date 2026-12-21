# data/ — manifest, verified fetch, deterministic compile

**Contract:** `manifest.yaml` is the single source of truth. `fetch.py` verifies SHA-256 before use, resumes partial downloads, retries with backoff, and raises typed errors. `compile.py` streams connectivity, normalizes per-neuron fan-in, subsamples, emits little-endian CSR float32 shards, and checksums them deterministically.

**Must never:** commit raw source tables, silently skip a missing or hash-mismatched file, write timestamps into compiled artifacts, or accept an output/input ratio below 20x without `--allow-low-ratio`.

## Quick commands

```bash
python data/fetch.py --profile core --dest bundle
python data/fetch.py --verify-all --profile core
python data/fetch.py --hash-only --id flywire_v783_annotations
python data/compile.py --subset 20000 --out artifacts/compiled/flywire_v783_n20000
```

See `DATA.md` at the repo root for tiers, schema, profiles, and licenses.
