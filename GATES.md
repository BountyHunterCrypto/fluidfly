# GATES.md — FLUIDFLY acceptance gates

Rules
- A gate passes only if its check runs unattended in CI, or is a checklist item
  with a named artifact and a signer.
- Gates are ordered. Do not start a track's gate N+1 before N passes.
- Waive with a reason and an expiry date. Never skip silently.
- A gate with no test is not a gate. Write the test first.

## G0 — preconditions
G0.1  Repo public, Actions enabled, branch protection on main.
G0.2  `make` on a clean checkout with no network produces a binary.
G0.3  `make size` prints all ceilings green; checkout under 200 MB.
G0.4  Surrogate backend runs with zero downloads.
G0.5  LICENSE, NOTICE, PROVENANCE.md, CONTRIBUTING, SECURITY present.

## L — legal (blocks release, not development)
L1  Every manifest entry has url, license, sha256, retrieval date.
L2  v630/v783 license verified as fetched and recorded as the true one.
L3  No GPL source compiled into the engine target; CI asserts the boundary.
L4  `--commercial` build refuses every CC BY-NC entry and passes on the CC BY set.
L5  CC BY attribution present in README and in every exported artifact header.
L6  No franchise name in any identifier; species binomials only.
L7  No decompiled binary, no scraped art or audio; all art procedural or CC0.
L8  No telemetry, no key required to run, no phone-home.

## P — physics
P1  tau > 0.5 asserted at config load; negative viscosity impossible.
P2  CFL <= 1 asserted every tick in debug, typed error on breach.
P3  Diffusion number <= 1/6 asserted every tick.
P4  Mass drift under tolerance over 10k ticks.
P5  Jacobi residual reported per tick and monotone across sweeps.
P6  Q-criterion cores published on the bus; threshold configurable, never inline.
P7  f=0 run coasts to dispersal and stays alive for 10k ticks.
P8  Viscosity ramp traverses nu_min to nu_max without divergence.
P9  Degradation is graceful: latency rises, function persists.

## B — brain
B1  NeuralSubstrate trait with four conforming backends.
B2  Per-neuron fan-in normalization at load, exposed as a parameter.
B3  Fan-in A/B: normalized beats raw on a fixed task; if raw doesn't saturate,
    the normalization is misconfigured.
B4  Caveat list present verbatim in every backend README.
B5  No document calls the output an upload.
B6  Tiered deployment: full, subsampled, surrogate; cross-tier consistency tested.
B7  full-cns runs at 10-20k subsample with 15 ms decimation.
B8  Plasticity module off by default, marked non-biological.
B9  Brain clock decoupled from sim tick; 240 Hz maintained under tick jitter.

## R — baselines (mandatory before any claim)
R1  Four controllers: connectome, degree-matched shuffle, uniform random, MLP of
    equal parameter count.
R2  Every benchmark table reports all four columns.
R3  Any row where the connectome loses is marked in the table itself.
R4  Shuffled-wiring A/B is a CI job, not a manual run.
R5  eon-bridge vs shiu parity correlation above threshold on identical input.

## X — the bridge (the unproven part)
X1  Sensory state to neuron drive mapping documented and parameterized.
X2  Descending readout to body force mapping documented and parameterized.
X3  Bridge is swappable by config with two implementations in-repo.
X4  Closed loop runs 60 s without divergence.
X5  Removing the brain collapses behavior to a stated baseline — prove it.

## D — determinism
D1  Partitioned RNG streams, one per subsystem, derived from the master seed.
D2  Twin run, same seed, byte-identical event log.
D3  Input tape round-trips and reproduces the log byte for byte.
D4  No wall-clock call reachable from sim logic.
D5  Snapshots content-addressed and versioned.
D6  Snapshot reload hash matches.
D7  N-to-N+1 snapshot migration produces a recorded diff.
D8  Every nondeterminism source listed in DETERMINISM.md with its pin.

## S — storage and data
S1  No committed file over 5 MB; LFS under 900 MB total.
S2  Raw source tables never stored — streamed and pruned.
S3  fetch.py hash-verifies, resumes, retries with backoff.
S4  compile.py beats 20x input-to-output ratio.
S5  Compile is deterministic: same manifest hash plus config, identical output.
S6  Kill mid-compile; next run resumes without re-streaming matched files.
S7  `make clean-local` returns the tree under 200 MB.
S8  PR jobs run surrogate-only, zero downloads, under 8 minutes.
S9  Nightly completes end to end with no manual step.
S10 Weekly hash re-verification opens an issue on drift.
S11 No credential in the tree; service account scoped to one folder.

## A — adapters
A1  Port conformance kit passes for every adapter.
A2  Null renderer, text renderer, canvas renderer all conform.
A3  Core purity grep fails the build on any UI import.
A4  No renderer call inside a tick.
A5  All four adapters launch from config with no rebuild.
A6  Metric sink blocks without stalling the sim; drops counted, not swallowed.
A7  A fifth adapter is addable from docs alone — verified by someone who has not
    read core source.

## E — economy and evolution
E1  Core boots and runs with all plugins absent.
E2  No dinosaur, item, or gene identifier appears in core.
E3  Currency has named faucets, sinks, and anti-idle-farm rules.
E4  Every item is a force term with a wire format and overlap rule.
E5  Plasticity cost scales with delta, not with level.
E6  Reproduction has carrying capacity enforced without a hard cap.
E7  Five power tracks each have a hard counter.
E8  Exploration driven by the novelty signal, no hardcoded waypoints.
E9  Item pickup edits the genome, not an inventory count.
E10 Any random valid genome round-trips (property test).
E11 Extinction and refugia defined; clade-at-zero behavior specified.

## Q — quality
Q1  Coverage 80% core, 60% overall.
Q2  Every public type documented; every module README states its contract.
Q3  Parameter reference generated from schema.
Q4  Perf floor 1e6 tracer-steps/sec single core, in BENCH.md, regression-gated.
Q5  All six workflows green on main for 5 consecutive runs.

## Z — release
Z1  `make demo` runs headless and prints the metrics table.
Z2  Sixty-second quickstart works on a clean machine by a fresh reader.
Z3  README states plainly what this is not: not a mind upload, not a validated
    emulation, connectome-constrained.
Z4  COSTS.md states free-tier limits plainly.
Z5  Mac and Linux installers pass a real-hardware smoke test or are marked
    experimental in README.
Z6  CHANGELOG covers everything since the last tag.
