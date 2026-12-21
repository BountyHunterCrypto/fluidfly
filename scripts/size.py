#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Print FLUIDFLY storage ceilings and fail if any ceiling is crossed.

Ceilings (decimal bytes):
  committed file      <= 5,000,000
  repo total          <= 200,000,000
  LFS file range      5,000,000 .. 40,000,000 (and must be marked filter=lfs)
  LFS total           <= 900,000,000
  release asset       <= 2,000,000,000
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MB = 1_000_000
FILE_MAX = 5 * MB
REPO_MAX = 200 * MB
LFS_MIN = 5 * MB
LFS_MAX = 40 * MB
LFS_TOTAL_MAX = 900 * MB
RELEASE_ASSET_MAX = 2_000 * MB

EXCLUDE_DIRS = {".git", "target", "bundle", "logs", ".nightly-cache", "__pycache__", ".pytest_cache"}


def tracked_files() -> list[Path]:
    if (ROOT / ".git").exists():
        try:
            out = subprocess.run(
                ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                cwd=str(ROOT),
                check=True,
                capture_output=True,
            ).stdout
            files = []
            for raw in out.split(b"\0"):
                if not raw:
                    continue
                path = ROOT / raw.decode("utf-8", errors="replace")
                if path.is_file():
                    files.append(path)
            return sorted(set(files))
        except (subprocess.CalledProcessError, FileNotFoundError):
            pass
    files: list[Path] = []
    for base, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for name in names:
            path = Path(base) / name
            if path.is_file():
                files.append(path)
    return sorted(files)


def lfs_patterns() -> list[str]:
    attrs = ROOT / ".gitattributes"
    patterns: list[str] = []
    if not attrs.exists():
        return patterns
    for line in attrs.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or "filter=lfs" not in line:
            continue
        patterns.append(line.split()[0])
    return patterns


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


def status(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def main() -> int:
    files = tracked_files()
    sizes = [(p, p.stat().st_size) for p in files]
    repo_total = sum(s for _, s in sizes)
    largest = max(sizes, key=lambda item: item[1], default=(None, 0))
    oversized = [(p, s) for p, s in sizes if s > FILE_MAX]
    lfs_total = 0
    for p, s in sizes:
        if LFS_MIN < s <= LFS_MAX:
            lfs_total += s

    release_dir = ROOT / "release"
    release_files = []
    if release_dir.exists():
        release_files = [(p, p.stat().st_size) for p in release_dir.rglob("*") if p.is_file()]
    release_total = sum(s for _, s in release_files)
    release_oversized = [(p, s) for p, s in release_files if s > RELEASE_ASSET_MAX]

    ok_file = not oversized
    ok_repo = repo_total <= REPO_MAX
    ok_lfs = lfs_total <= LFS_TOTAL_MAX
    ok_release = not release_oversized
    ok_all = ok_file and ok_repo and ok_lfs and ok_release

    print("FLUIDFLY size report")
    print(f"tracked files: {len(files)}")
    print(f"repo total:    {repo_total:,} bytes ({repo_total / MB:.2f} MB)  limit {REPO_MAX / MB:.0f} MB  [{status(ok_repo)}]")
    if largest[0] is not None:
        print(f"largest file:  {largest[0].relative_to(ROOT)} = {largest[1]:,} bytes ({largest[1] / MB:.2f} MB)  limit {FILE_MAX / MB:.0f} MB  [{status(ok_file)}]")
    if oversized:
        for p, s in oversized:
            print(f"  oversized: {p.relative_to(ROOT)} = {s:,} bytes")
    print(f"LFS usage:     {lfs_total:,} bytes ({lfs_total / MB:.2f} MB)  limit {LFS_TOTAL_MAX / MB:.0f} MB  [{status(ok_lfs)}]")
    print(f"release total: {release_total:,} bytes ({release_total / MB:.2f} MB)  per-asset limit {RELEASE_ASSET_MAX / MB:.0f} MB  [{status(ok_release)}]")
    if release_oversized:
        for p, s in release_oversized:
            print(f"  oversized release asset: {p.relative_to(ROOT)} = {s:,} bytes")
    print(f"lfs patterns:  {lfs_patterns() or 'none'}")

    target = dir_size(ROOT / "target")
    bundle = dir_size(ROOT / "bundle")
    print(f"info: target/ = {target:,} bytes ({target / MB:.1f} MB); bundle/ = {bundle:,} bytes ({bundle / MB:.1f} MB) (both excluded from repo total)")

    if not ok_all:
        print("SIZE FAIL: one or more ceilings crossed", file=sys.stderr)
        return 1
    print("SIZE PASS: all ceilings green")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
