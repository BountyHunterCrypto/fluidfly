# core.field

Deterministic field layer. Gate 1 shipped `grid.py` (minimal scalar grid). Gate 2
adds `lbm.py` and `invariants.py`:

- **D3Q19 LBM with BGK collision** and periodic streaming:
  `f_i(x+c_i,t+1) = f_i - (f_i - f_i^eq)/tau + F_i` (optional Guo forcing).
- **Viscosity:** `nu_lat = cs^2*(tau-0.5)` with `cs^2 = 1/3`; physical conversion
  `nu_m2_s = nu_lat*dx_m^2/dt_s`. `tau > 0.5` is enforced at config load and in
  `LBMField.set_tau`.
- **Hard invariants** (`invariants.py`): CFL (`max|u_lat| <= 1`), diffusion
  number (`D*dt/dx^2 <= 1/6`), and relative mass drift. Violations raise typed
  `InvariantError` subclasses (`CFLViolation`, `DiffusionNumberViolation`,
  `MassDriftViolation`, `TauViolation`); they are never warnings.
- **Diagnostics per tick:** vorticity, Q-criterion
  `Q = 0.5*(||Omega||^2 - ||S||^2)` (physical s^-2), local-maximum Q cores above
  the configured threshold, and a 3D periodic Jacobi pressure potential solving
  `laplacian(p) = -rho*div((u.grad)u)` with residual reported after each solve.
- **Degradation:** the engine's `set_tau`/`ramp_tau` provide a bounded viscosity
  ramp; clamps are logged. With zero forcing the flow coasts to dispersal while
  mass stays conserved.

Must never: know about rendering, adapters, plugins, or wall-clock time; silently
clamp or swallow an invariant violation; or import anything outside the allowed
stdlib surface in `core/manifest.json`.
