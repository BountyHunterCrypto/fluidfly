# tools

Developer and CI entry points (not imported by core):
- `check_core_purity.py` -- AST + manifest check that core only imports allowed stdlib and core modules.
- `ci.py` -- local CI: purity check, unit tests, Gate 1 demo.
- `gate1_demo.py` -- runs two seed-42 engines on the rest LBM grid and verifies byte-identical event logs and state hashes.
