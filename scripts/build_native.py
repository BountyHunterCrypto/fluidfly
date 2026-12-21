#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a native standalone executable with PyInstaller (optional tool).

Requires `pip install pyinstaller` on the build machine (PyInstaller does not
cross-compile: build Windows on Windows, Linux on Linux, macOS on macOS). This
script is optional; `scripts/build_binary.py` builds the offline stdlib zipapp.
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


def build(out_dir: Path, name: str = "fluidfly") -> Path:
    try:
        import PyInstaller  # noqa: F401
    except ModuleNotFoundError as exc:
        raise SystemExit(
            "PyInstaller is not installed. Run `python -m pip install pyinstaller` "
            "or use scripts/build_binary.py for the offline zipapp."
        ) from exc
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    work = ROOT / "build" / "pyinstaller"
    spec = ROOT / "build" / "pyinstaller-spec"
    work.mkdir(parents=True, exist_ok=True)
    spec.mkdir(parents=True, exist_ok=True)
    sep = os.pathsep
    data_arg = f"{ROOT / 'params' / 'fluidfly-1.0.json'}{sep}params"
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--name", name,
        "--distpath", str(out_dir),
        "--workpath", str(work),
        "--specpath", str(spec),
        "--paths", str(ROOT),
        "--add-data", data_arg,
        "--collect-submodules", "core",
        "--collect-submodules", "ports",
        "--collect-submodules", "adapters",
        "--collect-submodules", "plugins",
        "--hidden-import", "fluidfly_cli",
        str(ROOT / "fluidfly_cli.py"),
    ]
    proc = subprocess.run(cmd, cwd=str(ROOT))
    if proc.returncode != 0:
        raise SystemExit(f"PyInstaller failed with exit code {proc.returncode}")
    exe_name = name + (".exe" if os.name == "nt" else "")
    exe = out_dir / exe_name
    if not exe.exists():
        raise SystemExit(f"expected native executable not found: {exe}")
    return exe


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build native standalone FLUIDFLY executable")
    parser.add_argument("--out-dir", default=str(ROOT / "dist" / "native"))
    parser.add_argument("--name", default="fluidfly")
    args = parser.parse_args(argv)
    exe = build(Path(args.out_dir), args.name)
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    print(f"built native executable: {exe} ({exe.stat().st_size} bytes, sha256 {digest})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
