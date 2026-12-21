# params

Versioned parameter files. `fluidfly-1.0.json` is the default schema-version-3
set in SI units (grid 6x6x6, dt 0.05 s, tau 0.62, viscosity ramp [0.51, 2.0],
3 Jacobi pressure sweeps, Q threshold 0.004 s^-2, invariants enabled with mass
drift tolerance 1e-9). Schema v3 adds `agents`, `brain`, `coupling`, and
`scalar` sections, all disabled by default; enabling `coupling` requires both
`brain` and `agents`. Every simulation magic number must live here, never
inline in core. Unknown keys, missing keys, wrong types, `tau <= 0.5`, `tau`
outside the ramp, CFL > 1, or diffusion number > 1/6 are rejected at load with a
typed `ConfigError`.
