<!-- SPDX-License-Identifier: CC0-1.0 -->
# FLUIDFLY gate report — Gate 5 complete + Gate 6 hardening

Date: 2026-12-21. Repository: https://github.com/BountyHunterCrypto/fluidfly.

## What shipped

### Gate 5 (ports + five adapters)

- `ports/`: renderer (null/text/canvas), input (null/scripted/tape), clock
  (fixed/stepping), content pack (static/memory), storage (memory/file), metric
  sinks (null/memory/stdout/CSV/JSONL/optional Parquet), conformance kit
  `ports/conformance.py`.
- `adapters/`: headless scenario runner, TUI (ASCII heatmap + metrics + log),
  web dashboard (stdlib HTTP + HTML/JS canvas charts for Re/nu/rendezvous/
  latency histogram/reward/event log/field view + replay scrubber), creature sim
  (40-gene genomes, metabolism, market, terrain, plasticity), notebook
  (fifth-adapter example).
- `docs/ADAPTERS.md`, `tools/gate5_demo.py`, `tests/test_ports.py`,
  `tests/test_adapters.py`, `tests/test_game.py`.

### Gate 6 hardening (this pass)

- **E3-E11 contracts** in `adapters/game/creature_sim.py`:
  - named faucets/sinks + anti-idle-farm diminishing returns;
  - every market item is a force term with `fluidfly-item-v1` wire format and
    additive/max/replace overlap rule;
  - five power tracks each with a named hard counter applied per tick;
  - soft carrying-capacity birth probability with floor (no hard cap);
  - novelty-driven exploration via `SparseKC` (no hardcoded waypoints);
  - market purchases edit the genome (no inventory count);
  - extinction flag, refugia storage, and explicit reseed-at-zero;
  - 100 random genome round-trip property checks.
- **Offline binary:** `scripts/build_binary.py` builds `dist/fluidfly.pyz`
  (stdlib zipapp with embedded params); `fluidfly_cli.py`; `make binary`,
  `make all` builds binary first; `tests/test_binary.py` runs `version` and
  `demo --ticks 5`.
- **Coverage gate:** `tools/coverage_check.py` via coverage.py; measured
  **core 91.95% / overall 88.34%** (floors 80/60); `pr.yml` coverage job.
- **Commercial/attribution:** `data.manifest.check_commercial`,
  `data/compile.py --commercial`, README "Data attribution", attribution field
  in `artifact.json` and shard `meta.json`; tests.
- **Benchmark:** `tools/bench_tracers.py`: **134,584 tracer-steps/sec** single
  core pure Python; Q4 1e6 floor **not met** (recorded in BENCH.md).
- **CI:** PR gate now also builds/runs zipapp; coverage job added; 183 tests.

## Verification

```text
python tools/check_core_purity.py -> OK (31 files, zero forbidden imports)
python -m unittest discover -s tests -> Ran 183 tests ... OK
python tools/coverage_check.py -> core 91.95%, overall 88.34%, coverage OK
python scripts/ff.py test -> purity, tests, gate1/3/4/5 demos, baselines, params docs, size all pass
python scripts/ff.py binary -> dist/fluidfly.pyz built and runs
python tools/bench_tracers.py -> 134,584 tracer-steps/sec (below 1e6 floor, exit 1 by design)
```

## Explicitly not done / blocked

- Native standalone binary (no compiler/PyInstaller); zipapp needs Python.
- 1e6 tracer-steps/sec floor (pure Python 134,584/s).
- A7 independent fifth-adapter sign-off.
- CC BY attribution header in event logs/snapshots/metric files (README and
  compiled data artifacts have it).
- Full CNS manifest: MaleCNS v1.0 (weights/annotations/neurotransmitters) and
  BANC v888 meta are recorded with SHA-256/license/retrieval date; FlyWire v783
  synapses/skeleton tables remain pending hash verification, and the full
  profile has not been pulled end to end here.
- S6 mid-compile kill/resume test, S10 weekly verify observed run, S11 service
  account scoping, Q5 5 consecutive runs of six workflows, Z2 fresh-reader
  quickstart, Z5 native installers, Z6 release tags.
