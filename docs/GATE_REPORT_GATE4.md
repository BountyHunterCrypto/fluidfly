<!-- SPDX-License-Identifier: CC0-1.0 -->
# FLUIDFLY gate report — Gate 4 complete (replay, snapshots, metric sinks)

Date: 2026-12-21. Repository: https://github.com/BountyHunterCrypto/fluidfly.
Previous reports: `docs/GATE_REPORT.md` (Gate 2), `docs/GATE_REPORT_GATE3.md` (Gate 3).

## What shipped

### Input tape and replay (D3)

- `core/record/tape.py`: canonical JSONL `InputTape` (`seq`, `tick`, `kind`,
  `data`), non-decreasing tick ordering, replay cursor with missed-tick errors,
  SHA-256, write/read.
- Engine: `Engine(config, record_inputs=True)` records typed inputs
  (`set_tau`, `ramp_tau`, `inject_force`, `deposit_scalar`) for tick+1;
  `Engine(config, tape=...)` replays them and refuses other external inputs.
  `inject_force` applies a one-shot uniform lattice force on the next tick.
  Input events are published before application; order is deterministic.
- `tests/test_replay.py` proves recorded and replayed runs have identical event
  log bytes, log hash, state hash, and state dict (force + tau + scalar inputs).

### Snapshots (D5-D7)

- `core/record/snapshot.py`: content-addressed `<sha256>.json` store, format v2
  envelope with `state_hash` and `hash_algorithm: sha256`; migration v0->v1->v2
  (legacy raw state -> envelope -> hash fields) returns recorded diff steps;
  tampered state hash, wrong content address, and future format versions raise
  `SnapshotError`.
- Engine: `restore_state_dict` restores field populations/pressure, tau, RNG
  streams, mass reference, tracers, brain, brain clock, scalar field/sink
  tracking, pending force, impulse force, and pending inputs. Reload verifies
  state hash and continues exactly for 10 more ticks.
- `tests/test_snapshot.py` covers write/reload/continuation, v0/v1 migration,
  tamper rejection, and canonical JSON.

### Metric sinks (A6)

- `core/record/metrics.py`: `MetricSample`, `BoundedMetricQueue` (non-blocking
  offer, explicit `offered`/`dropped` counters), `MetricSink` protocol, and
  `MetricRecorder` event-bus listener. The simulation tick never calls a sink.
- `ports/metric_sinks.py`: null, memory, stdout, CSV, JSONL, and optional
  PyArrow Parquet sinks.
- `tests/test_metrics.py` proves a full queue counts drops without stalling the
  simulation and that a sink raising inside `write` is never touched by a tick.

### Tools / docs

- `tools/gate4_demo.py` (tape replay + snapshot reload/continuation), `scripts/ff.py gate4`,
  `Makefile gate4`.
- Updated `core/record/README.md`, `ports/README.md`, `DETERMINISM.md`,
  `GATE_STATUS.md`, `ARCHITECTURE.md`, `README.md`, `BENCH.md`, `CHANGELOG.md`.

## Test output (local)

```text
python tools/check_core_purity.py -> core purity: OK (31 files scanned, zero forbidden imports)
python -m unittest discover -s tests -> Ran 140 tests ... OK
python tools/gate1_demo.py -> GATE 1 OK (log sha256 250a6458..., state sha256 931cd3c64776d6e0...)
python tools/gate3_demo.py -> GATE 3 OK: closed loop stable for 60 s
python tools/gate3_baselines.py -> R-track baselines: OK (parity 0.9906)
python tools/gate4_demo.py -> GATE 4 OK: tape replay and snapshots verified
  tape sha256 03a591b4..., snapshot address d06966dd..., reload hash match, continuation match
python scripts/gen_params_doc.py --check -> PARAMETERS.md is up to date
python scripts/size.py -> SIZE PASS
```

## GATES.md movement

- **D3, D5, D6, D7:** TODO -> PASS.
- **A6:** TODO -> PASS (bounded queue, drops counted, sim unaffected).
- **Q4:** TODO -> PARTIAL (tracers exist; 1e6 tracer-steps/sec floor not met in pure Python).
- Remaining major tracks: Gate 5 ports/adapters (A1/A2/A5/A7), Gate 6 plugins/
  economy/evolution, L4/L5 commercial/attribution, Q1 coverage tooling, Q4 perf
  floor, Z1/Z5/Z6 release items, G0.2 compiled binary.

## Open questions / risks

1. **Pure-Python performance floor** remains the main Gate 6 risk.
2. **Snapshot circuit weights** are regenerated deterministically from the
   config seed (substrate graph hash is included in state); serializing full
   circuit matrices would be needed if seed/config ever changes across restore.
3. **Parquet sink** requires optional `pyarrow` (not a core dependency); tests
   skip when unavailable.
4. **Gate 5** (ports conformance + adapters) is next.
