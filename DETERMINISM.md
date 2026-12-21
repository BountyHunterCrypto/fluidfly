<!-- SPDX-License-Identifier: CC0-1.0 -->
# DETERMINISM.md

Every source of nondeterminism reachable from simulation logic and how it is
pinned. Anything not listed here must be assumed nondeterministic and kept out
of core.

| # | Source | Pin |
| --- | --- | --- |
| 1 | Random draws | PCG64 XSL-RR 128/64 implemented with explicit 64/128-bit integer arithmetic in `core/math/rng.py`; no `random` module. |
| 2 | Stream coupling | One stream per subsystem name; derived by `SHA-256("fluidfly:rng:v1|seed|name")`; tests prove draws on one stream do not affect another. |
| 3 | Python hash randomization | Built-in `hash()` is never used for seeds, stream names, or state ordering; SHA-256 is used instead. |
| 4 | libm transcendentals | No `log`/`exp`/`sin`/`cos` in state-affecting core paths. Gaussian noise uses a software `ln` (frexp + power series) and Acklam inverse CDF; the only libm call is `math.sqrt`, which IEEE-754 requires to be correctly rounded. |
| 5 | Floating-point arithmetic | CPython floats are IEEE-754 binary64; operations are plain `+ - * /` and `sqrt` with no FMA contraction. CI matrix covers CPython 3.11-3.13 on Linux, Windows, and macOS. |
| 6 | Summation order | Mass sums use `math.fsum` (exactly rounded, order-independent). LBM loops iterate fixed flat index order. |
| 7 | Dictionary / set ordering | Event JSON uses `sort_keys=True`; RNG snapshots sort stream names; sets are not serialized into state or events. |
| 8 | Byte serialization | Little-endian explicit (`struct` `<` formats); event logs are UTF-8 with LF endings and compact sorted-key JSON. |
| 9 | Non-finite floats | Rejected at event-log append time and at config validation; `allow_nan=False`. |
| 10 | Event ordering | Engine phase order is fixed and documented in `core/sim/engine.py`; `EventBus` appends before notifying listeners in subscription order. |
| 11 | Wall clock | No `time`/`datetime` import allowed in core (enforced by `core/manifest.json` and `tools/check_core_purity.py`). Tools may use `time.perf_counter` only for benchmark output, never for simulation state. |
| 12 | Concurrency / network | Core has no threads, async, subprocess, socket, or HTTP imports (purity gate). |
| 13 | Platform / endianness | Explicit little-endian packing and integer RNG arithmetic; no native-endian reinterpretation. |
| 14 | JSON float formatting | Python's shortest round-trip `repr` for floats (stable since 3.1) with compact separators. |
| 15 | Config defaults | Every simulation number is in versioned parameter files; strict validation and recorded migration steps; no inline magic numbers. |
| 16 | Gate 3 subsystem streams | Tracers draw only from the `agents` stream; graph generation, circuit weights and readout draw only from the `brain` stream. Enabling Gate 3 features does not consume draws from `sim`/`agents`/`brain` in another subsystem. |
| 17 | Brain dynamics | LIF and plasticity use only `+ - * /` and `sqrt`; no `exp/tanh/sin/cos` in state-affecting paths. Central-complex rotation is sub-stepped Euler + `sqrt` normalization. MLP baseline uses rational activation. |
| 18 | Brain clock | `BrainClock.advance(sim_dt_s)` uses an accumulator with an epsilon of `1e-12 * brain_dt`; 240 Hz rate is independent of tick jitter. Closed-loop state includes the accumulator. |
| 19 | Sparse graph iteration | CSR rows are sorted by presynaptic index; surrogate stub shuffles and Fisher-Yates use PCG64 `next_bounded` only; no Python `set` iteration enters state. |

## Verified today

- `tests/test_rng.py`: locked PCG64 and derived-stream vectors, partition test, Gaussian moments.
- `tests/test_determinism.py`: two seed-42 runs give identical event-log bytes, log hash, state hash, and state dict over the full LBM state.
- `tests/test_agents.py`: tracer determinism and stream partition (field stream untouched).
- `tests/test_coupling.py::test_closed_loop_is_deterministic`: two closed-loop runs (tracers + surrogate brain + bridge + force) produce identical event-log bytes, state hash, and state dict.
- `tests/test_replay.py`: recorded input tape (force injection, set_tau, ramp_tau, scalar deposit) replays byte-identical event log and state hash (D3).
- `tests/test_snapshot.py`: content-addressed v2 snapshot write/reload matches state hash and exact continuation; v0/v1 migration diffs recorded (D5-D7).
- `tools/gate1_demo.py`, `tools/gate3_demo.py`, `tools/gate4_demo.py`: repeatable byte-identical run artifacts in `artifacts/`.
- CI matrix (ubuntu/windows/macos x Python 3.11-3.13) green on commit `eb9a7bd`.

## Remaining notes

- Snapshot state includes `mass_reference`, tracers, brain/clock state, scalar
  field and `scalar_last_sink`, pending force, impulse force, and pending inputs,
  so restore continues exactly (tested by 10-tick continuation equality).
- `BrainController` circuit weights/readout matrices are regenerated
  deterministically from the config seed rather than serialized; the substrate
  graph hash is included in state.
- Cross-machine bit-identical verification is provided by the CI matrix; local
  runs cannot observe remote results.
- Input tape commands are restricted to `set_tau`, `ramp_tau`, `inject_force`,
  and `deposit_scalar`; replay mode refuses external inputs from any other
  source.
