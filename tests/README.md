# tests

Standard-library `unittest` suite. Run from the repository root:
`python -m unittest discover -s tests -v`.

- Gate 1: RNG partitioning and determinism, config validation/migration,
  event-log canonicalization, core purity, empty-grid determinism.
- Gate 2: D3Q19 LBM identities, viscosity, tau assertion, rest-field and vortex
  mass conservation, Guo forcing, invariant violations, Q-criterion cores,
  Jacobi pressure residual, viscosity-ramp clamp logging.
- Data plane: manifest loading/validation, verified fetch/cached/mismatch
  behavior, deterministic CSR compile, tooling and notebook checks.
