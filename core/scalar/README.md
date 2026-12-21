# core.scalar

Gate 3 advected command scalar layer.

- `ScalarField(nx, ny, nz)` holds cell concentrations with `deposit`, `mass`,
  `step`, and canonical little-endian `state_bytes`.
- `step(field, diffusion_m2_s, decay_per_tick)` applies conservative first-order
  upwind advection (`div(u*c)` face fluxes), 7-point central diffusion with
  `D_lat = D_phys*dt_s/dx_m^2`, and optional first-order decay. Periodic
  boundaries conserve mass to roundoff when decay is zero.
- Deposits reject negative/non-finite amounts and out-of-range cells; the step
  raises on non-finite concentrations. The engine reports delivery when sink
  concentration crosses the configured threshold.

Must never: wrap indices silently, accept non-finite deposits, read wall-clock
time, or contain content-pack concepts.
