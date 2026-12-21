#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Remove build caches, artifacts, and (by default) the pulled local bundle.

After this runs the checkout must be under 200 MB. Use --keep-bundle to keep
the downloaded bundle/ directory (it is gitignored and not part of repo size).
"""
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_MAX = 200_000_000


def dir_size(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for base, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += (Path(base) / name).stat().st_size
            except OSError:
                pass
    return total


def remove_tree(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)
        print(f"removed {path.relative_to(ROOT)}")


def clean_artifacts() -> None:
    artifacts = ROOT / "artifacts"
    if not artifacts.exists():
        return
    for child in artifacts.iterdir():
        if child.name in {".gitignore", "README.md"}:
            continue
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            child.unlink(missing_ok=True)
    print("cleaned artifacts/ (kept .gitignore and README.md)")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep-bundle", action="store_true", help="keep bundle/ (gitignored local data)")
    parser.add_argument("--all", action="store_true", help="also delete logs/")
    args = parser.parse_args()

    for name in ("target", ".nightly-cache", ".pytest_cache", ".mypy_cache", ".ruff_cache"):
        remove_tree(ROOT / name)
    if not args.keep_bundle:
        remove_tree(ROOT / "bundle")
    clean_artifacts()
    if args.all:
        logs = ROOT / "logs"
        if logs.exists():
            for child in logs.iterdir():
                if child.is_file():
                    child.unlink(missing_ok=True)
            print("cleaned logs/")

    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in {".git", "bundle"}]
        if "__pycache__" in dirs:
            shutil.rmtree(Path(base) / "__pycache__", ignore_errors=True)
            dirs.remove("__pycache__")
        for name in files:
            if name.endswith(".pyc"):
                (Path(base) / name).unlink(missing_ok=True)

    total = 0
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in {".git", "bundle"}]
        for name in names:
            try:
                total += (Path(base) / name).stat().st_size
            except OSError:
                pass
    print(f"checkout size (excluding .git and bundle/): {total:,} bytes ({total / 1_000_000:.2f} MB)")
    if args.keep_bundle and (ROOT / "bundle").exists():
        print(f"bundle kept: {dir_size(ROOT / 'bundle'):,} bytes (gitignored)")
    if total > REPO_MAX:
        print("CLEAN FAIL: checkout still exceeds 200 MB")
        return 1
    print("CLEAN PASS: checkout under 200 MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
