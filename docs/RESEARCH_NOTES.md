<!-- SPDX-License-Identifier: CC0-1.0 -->
# Research notes: comparable projects and what FLUIDFLY adopted

Research date: 2026-12-21. This file records the external references consulted
while hardening FLUIDFLY and the concrete decision taken for each. No third-party
code was copied; only published equations, algorithms, and design patterns were
used.

## Lattice-Boltzmann / fluid simulation

| Project | What it is | Reference | What FLUIDFLY adopted / rejected |
|---|---|---|---|
| **Palabos** | General-purpose C++ LBM framework (AGPLv3), Python/Java interfaces | https://palabos.unige.ch/ | Confirms D3Q19 BGK is a standard baseline and that a C++/native kernel is the usual way to scale beyond Python loops. FLUIDFLY keeps pure-Python core for determinism/portability and puts optional acceleration in `plugins/` + `native/` instead of linking C++ into core. |
| **OpenLB** | C++ LBM library (GPLv2) | https://www.openlb.net/ | Same pattern: mature LBM codes are compiled; FLUIDFLY's optional native tracer kernel follows that separation. |
| **waLBerla** | Block-structured C++ LBM framework with GPU backends | https://www.walberla.net/ | Shows high performance comes from compiled kernels and data layout; not adopted into core (would violate stdlib-only purity and add GPL/third-party dependencies). |
| **FluidX3D** | OpenCL GPU/CPU LBM, memory-efficient layouts | https://github.com/ProjectPhysX/FluidX3D | Demonstrates MLUPs/throughput focus; FLUIDFLY records its own benchmark in `BENCH.md` rather than comparing incomparable numbers. |
| **Lettuce** | PyTorch-based LBM in Python | https://github.com/lettucecfd/lettuce | Shows Python LBM ergonomics; depends on PyTorch/CUDA, rejected for core because FLUIDFLY requires a dependency-free deterministic core. |
| **TNL-LBM / JAX-LaB** | Modern compiled/JAX LBM implementations | https://link.springer.com/article/10.1007/s11227-026-08292-0 ; https://agupubs.onlinelibrary.wiley.com/doi/10.1029/2025MS005313 | Confirms the performance gap between interpreted Python and compiled/GPU backends; supports the optional-native-kernel design and the honest pure-Python vs native benchmark split. |

## Fly connectome simulation and benchmarks

| Project | What it is | Reference | What FLUIDFLY adopted |
|---|---|---|---|
| **Shiu et al. Drosophila brain model** | Whole-brain LIF model (FlyWire v630/v783), Brian2, MIT | https://github.com/philshiu/Drosophila_brain_model ; https://www.nature.com/articles/s41586-024-07763-9 | Published LIF constants (v_rest/v_threshold/tau_m/tau_syn/refractory) and weight normalization concept; our `ShiuSubstrate` is an original pure-Python implementation, not copied code. |
| **Eon Systems fly-brain** | Multi-framework ports (Brian2CUDA, PyTorch, NEST GPU, GeNN), GPL-2.0-or-later | https://github.com/eonsystemspbc/fly-brain | Kept strictly outside core; cloned only into gitignored `bundle/`, never linked. Our `eon-bridge` backend is a clean-room current-LIF bridge; parity with `shiu` is measured in tests (r ≈ 0.99). |
| **FlyScore** | Benchmark of published fly experiments with scrambled-wiring controls | https://github.com/LordKarV/flyscore | Validates our four-controller design (connectome, degree-matched shuffle, uniform random, equal-parameter MLP) and the LOSS-marking policy. FlyScore's richer behavioral task suite (sugar/bitter/looming/courtship) is a recommended future extension; current `core/brain/baselines.py` uses one deterministic propagation task plus parity. |
| **FlyBench** | 37 behavioural tasks on FlyWire/MaleCNS with shuffled controls | https://github.com/brandoncho369/flybench | Reinforces that connectome benchmarks must compare against scrambled wiring; FLUIDFLY reports all four columns and marks connectome losses. |
| **FlyWire** | Adult Drosophila connectome (v783: 139,255 neurons) | https://flywire.ai/ ; Dorkenwald et al. 2024 Nature 634:124-138 | Primary dataset in `data/manifest.yaml` (CC BY 4.0 v783 records); attribution emitted in every exported artifact (L5). |
| **MaleCNS v1.0 / BANC v888** | Additional connectomes | https://male-cns.janelia.org/ ; doi:10.7910/DVN/7WTH1N | Manifest entries added for MaleCNS weights/annotations/neurotransmitters and BANC meta/edgelist; compile adapters not yet written. |

## Determinism, replay, and testing

| Source | Key idea | How FLUIDFLY applies it |
|---|---|---|
| **Deterministic simulation testing / event sourcing** (https://simcraft.io/blog/2026-11-18-deterministic-simulation-testing ; https://cacm.acm.org/practice/deterministic-record-and-replay) | A run is a pure function of config, seed, and external inputs; record only nondeterministic inputs; keep canonical event logs with sequence/time/schema/payload; version checkpoints | `DETERMINISM.md` lists every nondeterminism source and pin; `InputTape` records typed external inputs; `EventLog` has seq/tick/kind/canonical payload + attribution; snapshots are content-addressed v2 with state hash and v0/v1 migration. |
| **Event sourcing patterns** (https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/event-sourcing-pattern.html) | Event store is durable authority; replay rebuilds state; side effects isolated | Engine tick never calls sinks/renderers; `MetricRecorder` offers to bounded queue; consumers drain outside ticks; event log is deterministic. |
| **Python-to-native packaging research** | PyInstaller 6.22.3 supports Python 3.8-3.15; ziglang PyPI package provides standalone `zig cc` | Adopted: `scripts/build_native.py` + CI native-binary matrix; `native/fast_tracers.c` + `plugins/native_tracers.py` for Q4; zipapp remains offline fallback. |

## Artificial life / creature-sim design

| Source | Key idea | How FLUIDFLY applies it |
|---|---|---|
| **Creatures / Black & White retrospectives** (https://www.eurogamer.net/black-and-white-lionhead-peter-moylneux-retrospective-google-deepmind-gemini-ai ; https://www.alanzucconi.com/2020/07/27/the-ai-of-creatures) | Believable agents need bounded drives, simple perceptrons/decision rules, player-shaped feedback, and clear cause/effect; small sets of desires beat unbounded goal lists | Creature-sim adapter: bounded genes [0,1], six behavior dimensions, soft carrying capacity, anti-idle-farm, plasticity cost proportional to delta, five power tracks with hard counters, novelty exploration; no sentience claims. |
| **Artificial life simulator design notes** (https://worldofhelios.com/blog/artificial-life-simulation-design ; https://joelholder.com/2026/03/02/evo-lumen-life-building-a-living-artificial-ecosystem-in-the-browser) | Separate genome from lifetime state; energy budget drives selection; bounded nonlinear terms; multi-objective fitness; validate under parameter sweeps | FLUIDFLY's `plugins/genetics.py` keeps genome/ranges and delta-scaled plasticity; `plugins/items.py` edits genome (required by GATES E9) while behavior is runtime state; energy budget (metabolism, counters, plasticity, reproduction) is bounded and deterministic. |

## Decisions and trade-offs

- **Pure-Python core** is kept for zero-dependency determinism and easy review;
  optional native acceleration lives outside core (`plugins/native_tracers.py`
  + `native/fast_tracers.c`) and is bit-identical to the reference.
- **Native executable** uses PyInstaller (onefile, per-OS) as an optional build
  path; offline `make binary` still produces the stdlib zipapp without network
  or third-party tools.
- **Benchmark scope**: current R-track benchmark is a small synthetic propagation
  task plus parity, not a full FlyScore/FlyBench behavioral battery; extending
  with published sugar/bitter/looming tasks on compiled FlyWire data is the
  highest-value future improvement.
- **Full CNS data** remains blocked by network throughput for multi-GB tables;
  no unverified hashes or licenses were invented.
