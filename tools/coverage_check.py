#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Line coverage gate (GATES Q1): core >= 80%, overall >= 60%.

Uses `coverage.py` when installed (C-accelerated, CI installs it in the
coverage job). This is a developer/CI tool only; core has no dependency on it.
Overall covers core, ports, adapters, and plugins.
"""
from __future__ import annotations

import argparse
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_MIN = 80.0
OVERALL_MIN = 60.0
OVERALL_DIRS = ("core", "ports", "adapters", "plugins")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Coverage gate (needs coverage.py)")
    parser.add_argument("--show-files", action="store_true")
    args = parser.parse_args(argv)
    try:
        import coverage  # type: ignore
    except ModuleNotFoundError:
        print("coverage.py is required for this gate: python -m pip install coverage", file=sys.stderr)
        return 2
    cov = coverage.Coverage(source=list(OVERALL_DIRS), data_file=None)
    cov.start()
    loader = unittest.TestLoader()
    suite = loader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
    cov.stop()
    if not result.wasSuccessful():
        print(stream.getvalue(), file=sys.stderr)
        print("coverage run: tests failed", file=sys.stderr)
        return 1
    data = cov.get_data()
    measured = {Path(f).resolve() for f in data.measured_files()}

    def pct(dirs):
        hit = total = 0
        per = {}
        for d in dirs:
            base = ROOT / d
            if not base.exists():
                continue
            for path in sorted(base.rglob("*.py")):
                if "__pycache__" in path.parts:
                    continue
                resolved = path.resolve()
                if resolved not in measured:
                    continue
                _fn, statements, _excluded, missing, _fmt = cov.analysis2(str(resolved))
                if not statements:
                    continue
                total += len(statements)
                hit += len(statements) - len(missing)
                per[str(path.relative_to(ROOT)).replace("\\", "/")] = (len(statements) - len(missing), len(statements))
        return (100.0 * hit / total if total else 0.0), hit, total, per

    core_pct, core_hit, core_total, core_per = pct(("core",))
    overall_pct, overall_hit, overall_total, overall_per = pct(OVERALL_DIRS)
    print(f"FLUIDFLY coverage ({result.testsRun} tests, coverage.py)")
    print(f"  core:    {core_pct:.2f}% ({core_hit}/{core_total} lines) floor {CORE_MIN:.0f}% "
          f"[{'PASS' if core_pct >= CORE_MIN else 'FAIL'}]")
    print(f"  overall: {overall_pct:.2f}% ({overall_hit}/{overall_total} lines) floor {OVERALL_MIN:.0f}% "
          f"[{'PASS' if overall_pct >= OVERALL_MIN else 'FAIL'}]")
    if args.show_files:
        for name, (h, t) in sorted(core_per.items()):
            if t:
                print(f"    core {name}: {100.0 * h / t:.1f}% ({h}/{t})")
        for name, (h, t) in sorted(overall_per.items()):
            if not name.startswith("core/") and t:
                print(f"    overall {name}: {100.0 * h / t:.1f}% ({h}/{t})")
    ok = core_pct >= CORE_MIN and overall_pct >= OVERALL_MIN
    print("coverage: OK" if ok else "coverage: FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
