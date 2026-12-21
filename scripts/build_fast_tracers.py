#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build the optional native tracer kernel shared library.

Compiler discovery: $CC, then `python -m ziglang cc` (ziglang pip package),
then gcc/clang/cc on PATH. Offline pure-Python core works without this.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "native" / "fast_tracers.c"


def default_lib_path() -> Path:
    if sys.platform.startswith("win"):
        return ROOT / "native" / "fast_tracers.dll"
    if sys.platform == "darwin":
        return ROOT / "native" / "libfast_tracers.dylib"
    return ROOT / "native" / "libfast_tracers.so"


def _candidates():
    env = os.environ.get("CC")
    if env:
        yield env.split()
    yield [sys.executable, "-m", "ziglang", "cc"]
    for name in ("gcc", "clang", "cc"):
        path = shutil.which(name)
        if path:
            yield [path]


def find_compiler():
    for cand in _candidates():
        try:
            proc = subprocess.run(cand + ["--version"], capture_output=True, text=True, timeout=30)
            if proc.returncode == 0:
                return cand
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def build(out: Path | None = None) -> Path:
    out = Path(out) if out is not None else default_lib_path()
    compiler = find_compiler()
    if compiler is None:
        raise SystemExit("no C compiler found (need $CC, ziglang, gcc, or clang)")
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = compiler + ["-shared", "-O3", "-ffp-contract=off", "-o", str(out), str(SRC)]
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        raise SystemExit(f"compiler failed with exit code {proc.returncode}: {' '.join(cmd)}")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build optional native tracer kernel")
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    out = build(Path(args.out) if args.out else None)
    digest = hashlib.sha256(out.read_bytes()).hexdigest()
    print(f"built {out} ({out.stat().st_size} bytes, sha256 {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
