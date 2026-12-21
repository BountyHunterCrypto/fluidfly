# core.sim

Tick scheduler, event bus, and deterministic engine.

- `engine.py` owns the D3Q19 field, partitioned RNG streams, event bus/event log,
  mass reference, and hard-invariant checks. It advances only by integer ticks;
  there is no ambient clock, no wall-clock time, and no display or I/O concern.
- Per-tick phase order is fixed: LBM collision+streaming -> invariants ->
  Q-criterion rendezvous candidates -> `field_tick` diagnostics -> `rendezvous`
  events -> deterministic RNG draw -> `sample` every `sample_every` ticks.
- `bus.py` (`EventBus`) wraps `EventLog`: publish appends the event first, then
  notifies synchronous listeners in subscription order. Listeners are observers
  and must not mutate simulation state or the log.
- `set_tau` raises `TauViolation` outside `[tau_min, tau_max]`; `ramp_tau`
  clamps to the ramp and logs `viscosity_clamped` when it fires.
- `state_dict`/`state_hash` cover tick, tau, full populations, pressure
  potential, and RNG stream states.

Must never: call a renderer inside a tick, read wall-clock time, catch and
continue past an invariant violation, or import display/network/game concerns.
