#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local CI entry point: purity gate, unit tests, Gate 1 determinism demo."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(label: str, args) -> int:
    print(f"\n== {label} ==")
    proc = subprocess.run(args, cwd=str(ROOT))
    print(f"== {label}: exit {proc.returncode} ==")
    return proc.returncode


def main() -> int:
    steps = [
        ("core purity", [sys.executable, str(ROOT / "tools" / "check_core_purity.py")]),
        ("unit tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]),
        ("gate 1 demo", [sys.executable, str(ROOT / "tools" / "gate1_demo.py")]),
    ]
    for label, args in steps:
        rc = run(label, args)
        if rc != 0:
            return rc
    print("\nCI OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
