# BENCH.md

Benchmark log. Numbers are measured on the development workstation (Windows, Python 3.15.2, pure Python) unless stated. Re-measure on CI hardware before comparing.

## Gate 2 baseline (2026-12-20)

| Measurement | Result | Notes |
|---|---|---|
| Unit suite (`python -m unittest discover -s tests`) | 70 tests pass in ~17 s | Core tests + data-plane tests. |
| Gate 1 determinism demo (`tools/gate1_demo.py`) | 1000 ticks, 1101 events, 162,231 event bytes | Seed 42, 6×6×6 rest LBM grid; event-log SHA-256 `22f56e425b7d032a1128d3b4d2aa01a4067adb300705d4e1d5f5ebf79565297d`; state SHA-256 prefix `e22a8c0f098960c4`; twin run byte-identical. |
| Demo timing | run a 5.54 s, run b 5.88 s; ~170 ticks/sec | Pure Python, interpreted, single process. |
| Compile `--subset 20000` (FlyWire v783 Parquet) | 318,232 nnz, 2,787,075 bytes, 37.41x input/output | Input 104,270,629 bytes; artifact.json SHA-256 `1f7053dcb0ee33b9043747150c98d4b024fa1bdfee651157f0ad79d4b6064995`; repeat run byte-identical. |
| Core bundle pull (`core`) | 1,765,616,707 bytes including repos; 48.7 s | 6 files (992,454,716 bytes) + 2 repo clones; 0 bytes downloaded on re-run because cache verified. |
| Repo size | ~6 MB tracked before docs; well under 200 MB | See `python scripts/size.py` for current numbers. |
| Core purity | OK, 18 files scanned, zero forbidden imports | AST scan + `core/manifest.json`. |

## Gate 6 target (not yet measured)

The project brief sets a performance floor of **1,000,000 tracer-steps per second on a single core**, recorded here and not regressed. Gate 2 does not implement tracer advection, so no tracer-step number is claimed yet. When Gate 3 lands, add:

```text
tracer_steps_per_second = (n_agents * n_ticks) / elapsed_seconds
```

with Python version, hardware, and whether an optimized extension is used recorded. Pure Python is not expected to reach the floor without an optimized backend; that is a known Gate 6 risk, not a hidden claim.

## Benchmark hygiene

- Always state Python version, hardware, tick count, and parameter file.
- Benchmark tables for controllers must report all four baselines: real connectome, degree-matched shuffled wiring, uniform random graph, plain MLP of equal parameter count. If the connectome does not beat shuffled wiring on a task, the row says so.
- Do not compare against numbers measured with different parameter files; record the config hash from `run_start`.
