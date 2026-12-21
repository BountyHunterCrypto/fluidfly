#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Smoke-test the PyInstaller native executable in dist/native."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    name = "fluidfly.exe" if sys.platform.startswith("win") else "fluidfly"
    exe = ROOT / "dist" / "native" / name
    if not exe.exists():
        print(f"native executable missing: {exe}", file=sys.stderr)
        return 1
    for args in (["version"], ["demo", "--ticks", "5"]):
        proc = subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=120)
        if proc.returncode != 0:
            print(proc.stdout + proc.stderr, file=sys.stderr)
            return proc.returncode
        print(proc.stdout.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
