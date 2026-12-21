# core.agents

Gate 3 Lagrangian tracer layer.

- `TracerSystem(count, bounds_m, rng)` creates tracers at uniform random
  positions using the partitioned `agents` PCG64 stream.
- `step(field, dt_s, diffusion_m2_s, rng)` applies
  `x += u*dt + sqrt(2*D*dt)*N(0,1)` in metres, sampling velocity from the
  nearest LBM cell (`u_phys = u_lat*dx_m/dt_s`) and wrapping periodically.
- Exposes centroid/spread diagnostics and JSON-safe `state_dict`/`restore`.

Must never: use any RNG stream other than the injected `agents` stream, read
wall-clock time, import display/network/ports/plugins code, or advect without a
field. It knows nothing about brains, species, items, or genes.
