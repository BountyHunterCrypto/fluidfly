# core.config

Versioned parameter schema, strict validation, and forward migration.

- Current schema: **version 3** (`schema.py`). v2 added viscosity ramp bounds
  (`physics.tau_min`, `physics.tau_max`) and `invariants`; v3 adds Gate 3
  sections `agents`, `brain`, `coupling`, and `scalar` (all disabled by default,
  so Gate 1/2 behavior is unchanged).
- `params/fluidfly-1.0.json` is the default v3 parameter file. Every simulation
  magic number lives there, never inline in core.
- Validation fails loud with typed `ConfigError` listing every issue: unknown or
  missing keys, wrong types, booleans-as-ints, non-finite numbers, `tau <= 0.5`,
  `tau` outside `[tau_min, tau_max]`, `tau_max < tau_min`, CFL > 1, diffusion
  number > 1/6, and future schema versions.
- Migration: legacy flat v0 -> v1 -> v2 -> v3, v1 -> v2 -> v3, and v2 -> v3,
  each step recorded in the returned `steps` list; unknown legacy keys raise.
  Migration does not mutate its input.

Must never: silently clamp a bad value, accept an unknown schema version, or
contain inline simulation magic numbers.
