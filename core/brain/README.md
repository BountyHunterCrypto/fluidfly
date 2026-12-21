# core.brain

Gate 3 brain layer. Original implementations written from published equations;
no external source code is copied into core.

## Modules

- `graph.py` — `CSRGraph` (postsynaptic rows), per-neuron fan-in normalization,
  degree-matched shuffled wiring, uniform random graph, synthetic degree-matched
  surrogate generator, and compiled-artifact loader (little-endian int32/float32).
- `lif.py` — deterministic LIF population with conductance and current modes,
  refractory period, spike-driven sparse propagation, and JSON-safe state.
- `substrate.py` — `NeuralSubstrate` ABC, `BrainClock` (240 Hz decoupled from the
  sim tick), and four conforming backends: `surrogate`, `shiu`, `full-cns`
  (15 ms decimation), `eon-bridge` (clean-room current-LIF bridge).
- `circuits.py` — `SparseKC` k-of-n novelty detector, `CentralComplex` heading
  integrator, `TDAgent` linear TD(lambda) with eligibility traces,
  `DescendingReadout`, and `BrainController`.
- `plasticity.py` — optional trace-based plasticity, **off by default and
  explicitly non-biological**.
- `baselines.py` — four mandatory controllers (connectome, degree-matched
  shuffle, uniform random, equal-parameter MLP), benchmark table with LOSS marks,
  and the eon-bridge/shiu parity check.

## Caveats (verbatim across every backend)

- This backend is a reduced model, not a mind upload or a validated emulation of a real insect brain.
- Spike outputs are model artifacts, not evidence of subjective experience.
- Wiring is connectome-constrained at best; missing neuromodulation, development, and body feedback are not represented.
- Benchmarks must report all four baselines; do not claim connectome superiority without them.
- Plasticity is disabled by default and is explicitly non-biological when enabled.

Must never: import ports/adapters/plugins/network/display, read wall-clock time,
use libm transcendentals in state-affecting paths, or call the output a validated
emulation. Backend READMEs live under `backends/<name>/README.md`.
