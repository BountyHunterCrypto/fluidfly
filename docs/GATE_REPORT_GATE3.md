<!-- SPDX-License-Identifier: CC0-1.0 -->
# FLUIDFLY gate report — Gate 3 complete (agents, brain, coupling, scalar)

Date: 2026-12-21. Repository: https://github.com/BountyHunterCrypto/fluidfly.
Previous report: `docs/GATE_REPORT.md` (Gate 2).

## What shipped

### Agents (`core/agents`)

- `TracerSystem` with periodic physical-domain positions, `u*dt + sqrt(2Ddt)*N(0,1)`
  from the partitioned `agents` PCG64 stream, nearest-cell velocity sampling
  (`u_phys = u_lat*dx_m/dt_s`), centroid/spread diagnostics, state round-trip.

### Brain (`core/brain`)

- `CSRGraph`: canonical postsynaptic CSR, per-neuron fan-in normalization
  (`brain.fan_in_normalization`), degree-matched shuffled wiring, uniform random
  graph, synthetic degree-matched surrogate generator (zero downloads), and
  compiled FlyWire v783 artifact loader (little-endian int32/float32).
- `LIFNetwork`: deterministic conductance/current LIF with refractory period,
  spike-driven sparse propagation, state round-trip.
- `NeuralSubstrate` ABC + four conforming backends: `surrogate`, `shiu`
  (conductance reference), `full-cns` (15 ms decimation, 10-20k subsample),
  `eon-bridge` (clean-room current-LIF bridge; external GPL Eon never linked).
- Subcircuits: `SparseKC` k-of-n novelty, `CentralComplex` heading integrator,
  `TDAgent` linear TD(lambda) with eligibility traces, `DescendingReadout`,
  `BrainController`, `BrainClock` (240 Hz decoupled from tick), optional
  non-biological `Plasticity` off by default.
- Baselines: connectome, degree-matched shuffled wiring, uniform random graph,
  equal-parameter MLP; table with all four columns and `LOSS` marks; parity check.

### Coupling and scalar (`core/coupling`, `core/scalar`)

- Two config-selectable bridges (`linear`, `saturating`) for sensory-to-feature
  and readout-to-force mappings.
- `ForceAssembler`: `f = alpha*a_desc - beta*grad(p) + gamma*(omega x u)` with
  per-component clamp and clamp count logged as `force_clamped`.
- `ScalarField`: conservative upwind advection-diffusion with deposits, decay,
  canonical bytes; engine delivery events trigger TD reward.

### Engine / config / docs

- Schema **v3** adds `agents`, `brain`, `coupling`, `scalar` (all disabled by
  default); v2 -> v3 migration recorded. Gate 1/2 default logs unchanged except
  schema version in `run_start`.
- Engine closed-loop phase order and six sensory features documented in
  `core/sim/README.md`; closed-loop state hash includes tracers, brain, clock,
  scalar, pending force.
- Docs: `core/brain/README.md`, four backend READMEs with the verbatim caveat
  list, `core/agents/README.md`, `core/coupling/README.md`,
  `core/scalar/README.md`, updated README/ARCHITECTURE/BENCH/CHANGELOG/
  DETERMINISM/PARAMETERS/GATE_STATUS.
- CI: `pr.yml` gains a `baselines` job (`tools/gate3_baselines.py`).

## Test output (local)

```text
python tools/check_core_purity.py -> core purity: OK (28 files scanned, zero forbidden imports)
python -m unittest discover -s tests -> Ran 125 tests in 35.448s, OK
python tools/gate1_demo.py -> GATE 1 OK: determinism proof passed
  log sha256 20039a370bbf3601123aea3c5c13c85088f49ba9451d625fbc0c97c997c1c7ec (twin identical)
  state sha256 prefix 931cd3c64776d6e0 (twin identical)
python tools/gate3_demo.py -> GATE 3 OK: closed loop stable for 60 s
  1200 ticks, 60.0 s sim, 14,400 brain steps, 98,746 spikes, CFL 0.457111,
  mass drift 2.11e-11, 120 closed_loop events, 1200 force-clamped ticks
python tools/gate3_baselines.py -> R-track baselines: OK
  seed 123: connectome 0.3333 / shuffled 0.3333 / random 0.3333 / mlp 0.2500
  seed 321: connectome 0.1667 / shuffled 0.1667 / random 0.1667 / mlp 0.0000
  eon-bridge vs shiu parity correlation: 0.9906
```

## Gate coverage (Gate 3 tracks)

- **B1-B9:** all pass; see `GATE_STATUS.md` for test names. Fan-in A/B raw
  saturates (max rate ~228 Hz, 46/48 active) while normalized wins the
  localized-response task.
- **R1-R5:** all pass; all four columns, LOSS marking, CI job, parity 0.9906.
- **X1-X5:** all pass; bridges swappable by config, 60 s closed loop, passive
  baseline (KE = 0, no actuator) proves brain removal collapses behavior.
- **DETERMINISM:** closed-loop twin run byte-identical (event log + state hash).
- **GATES.md status:** `GATE_STATUS.md` updated; remaining open items are Gate 4
  (replay/snapshots), Gate 5 (ports/adapters), Gate 6 (plugins, perf floor,
  release/legal items), plus branch protection and pure-Python perf risk.

## Open questions / risks

1. **Perf floor:** Gate 6 `1e6 tracer-steps/sec` is still not achievable in pure
   Python; tracers currently run inside the LBM loop at ~200 ticks/s on 6^3.
2. **Branch protection:** repository is public, Actions green, and `main` is now
   protected (required checks `surrogate-only gate` and `shuffled-wiring A/B
   (surrogate-only)`, linear history, no force pushes/deletions).
3. **Full-CNS backend:** engine factory currently uses a surrogate graph when no
   artifact is passed; direct `FullCNSSubstrate(graph)` and
   `load_compiled_artifact(path)` are implemented and tested with the 20k local
   artifact. Wiring artifact path selection into config is a Gate 4/5 item.
4. **Plasticity:** off by default and non-biological; state snapshot restore is
   implemented but not part of any default run.
