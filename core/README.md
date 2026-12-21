# core/ — FLUIDFLY simulation core

**Contract:** pure, deterministic, headless simulation logic. Allowed external imports are declared in `core/manifest.json`: standard library plus `math` (libm) only. No renderer, framework, terminal writer, HTTP client, game engine, plugin, ambient clock, or global mutable state.

**Must never:** import anything outside `core/manifest.json`; read the wall clock; write to a terminal or file as part of a tick; silently clamp or swallow an invariant violation; contain species, item, or gene logic that belongs in plugins.

## Module contracts

| Module | Status | Contract | Must never |
|---|---|---|---|
| `math` | Implemented | Partitioned PCG64 RNG streams, deterministic Gaussian, state snapshot/round-trip. | Use `random`, `secrets`, OS entropy, or share state across streams. |
| `config` | Implemented | Versioned schema v2, strict typed validation, forward migration v0/v1 -> v2. | Silently clamp, accept unknown versions, or inline magic numbers. |
| `record` | Implemented | Canonical event log (`fluidfly-eventlog-v1`) with SHA-256 digest and byte round-trip. | Include timestamps or platform formatting. |
| `field` | Implemented (Gate 2) | D3Q19 BGK LBM, periodic streaming, Guo forcing, invariants, Q-criterion, Jacobi pressure, viscosity ramp. | Know about rendering or swallow invariant violations. |
| `sim` | Implemented (Gate 2) | Deterministic tick engine, event bus, diagnostics, state hash. | Read ambient time or call adapters. |
| `brain` | Implemented (Gate 3) | LIF substrate + four backends (`surrogate`, `shiu`, `full-cns`, `eon-bridge`), sparse KC novelty, heading, TD(lambda), baselines. | Present a surrogate as a fly brain; call output an upload. |
| `agents` | Implemented (Gate 3) | Lagrangian tracers, advection/diffusion with the `agents` RNG stream. | Advect without a field or reuse another stream. |
| `coupling` | Implemented (Gate 3) | Linear/saturating bridge selected by config; force assembly with counted clamps. | Encode unverified biological claims; hide clamps. |
| `scalar` | Implemented (Gate 3) | Conservative advected command scalars with deposits and decay. | Wrap indices or accept non-finite deposits. |

Each module has its own `README.md` with the detailed contract. `core/manifest.json` is the machine-readable purity contract. Run `python tools/check_core_purity.py` and `python -m unittest discover -s tests -v` from the repository root.
