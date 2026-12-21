# tools

Developer and CI entry points (not imported by core):
- `check_core_purity.py` -- AST + manifest check that core only imports allowed stdlib and core modules.
- `ci.py` -- local CI: purity check, unit tests, Gate 1 demo.
- `gate1_demo.py` -- runs two seed-42 engines on the rest LBM grid and verifies byte-identical event logs and state hashes.
- `gate3_demo.py`, `gate3_baselines.py` -- 60 s closed-loop demo and four-controller baseline/parity table.
- `gate4_demo.py` -- tape replay, snapshot reload and continuation proof.
- `gate5_demo.py` -- port conformance and all five adapters launched from config.
- `gate6_plugins_demo.py` -- E1-E11 plugin proof (economy, genetics, items, power, reproduction, exploration).
- `coverage_check.py` -- coverage.py floors: core >= 80%, overall >= 60%.
- `bench_tracers.py` -- pure-Python and optional native-kernel tracer throughput; Q4 1e6 tracer-steps/sec floor (exits non-zero below floor).
- `eon_bridge_server.py` -- reference JSON-lines brain server.
