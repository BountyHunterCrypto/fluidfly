# eon_bridge backend

Clean-room current-LIF bridge backend on a CSR graph. External GPL Eon code is never linked into core; parity is measured against the shiu backend.

Must never: call the network, read wall-clock time, or present model output as a validated emulation.

## Caveats (verbatim across every backend)

- This backend is a reduced model, not a mind upload or a validated emulation of a real insect brain.
- Spike outputs are model artifacts, not evidence of subjective experience.
- Wiring is connectome-constrained at best; missing neuromodulation, development, and body feedback are not represented.
- Benchmarks must report all four baselines; do not claim connectome superiority without them.
- Plasticity is disabled by default and is explicitly non-biological when enabled.
