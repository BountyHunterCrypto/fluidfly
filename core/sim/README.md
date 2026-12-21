# core.sim

Tick scheduler, event bus, and deterministic engine.

- `engine.py` owns the D3Q19 field, partitioned RNG streams, event bus/event log,
  mass reference, hard-invariant checks, and optional Gate 3 closed-loop
  subsystems (`TracerSystem`, `BrainController`, bridge, `ForceAssembler`,
  `ScalarField`). Gate 3 features are disabled by default in schema v3, so Gate
  1/2 logs and behavior are unchanged unless enabled.
- Per-tick phase order is fixed: LBM collision+streaming (using the force
  assembled on the previous tick, if any) -> invariants -> Q-criterion cores ->
  `field_tick` diagnostics -> `rendezvous` events -> closed-loop update (tracer
  advection, scalar deposit/advection/delivery reward, brain steps at 240 Hz,
  force assembly) -> `sample` every `sample_every` ticks.
- Closed-loop sensory features are six documented values: scaled mean lattice
  velocity `(ux,uy,uz)`, normalized tracer centroid `(x,y)` in `[-1,1]`, and
  normalized tracer spread. The selected bridge maps them to brain features;
  `BrainController` maps features to per-neuron drive (first <= 64 neurons).
- Reward comes only from scalar delivery outcomes (`delivery` events) and is
  applied through TD(lambda); no hand-written rule table.
- `set_tau` raises `TauViolation` outside `[tau_min, tau_max]`; `ramp_tau`
  clamps to the ramp and logs `viscosity_clamped`. Force clamps are counted by
  `ForceAssembler` and logged as `force_clamped`.
- `state_dict`/`state_hash` cover tick, tau, full populations, pressure
  potential, RNG stream states, and (when enabled) tracer positions, brain and
  brain-clock state, scalar field, and pending force.

Must never: call a renderer inside a tick, read wall-clock time, catch and
continue past an invariant violation, or import display/network/game concerns.
