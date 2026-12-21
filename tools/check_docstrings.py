#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Q2 documentation audit: public API docstrings and module README contracts.

Checks:
  1. Every Python module under core/, ports/, plugins/, adapters/ has a docstring.
  2. Every top-level public class/function in those packages has a docstring.
  3. Every public method of every public class under core/ has a docstring.
  4. Every package under core/, ports/, plugins/, adapters/ has a README.md
     (module contract) that is non-empty.

Exit code 0 when clean, 1 when anything is missing. Use --list to print gaps.
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGES = ("core", "ports", "plugins", "adapters")
CORE_METHOD_PACKAGES = ("core",)


def _is_public(name: str) -> bool:
    return not name.startswith("_")


def collect_gaps(root: Path = ROOT) -> list[str]:
    """Return human-readable descriptions of every documentation gap."""
    gaps: list[str] = []
    for package in PACKAGES:
        package_dir = root / package
        if not package_dir.is_dir():
            continue
        for path in sorted(package_dir.rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            rel = path.relative_to(root)
            if ast.get_docstring(tree) is None:
                gaps.append(f"{rel}: module docstring missing")
            for node in tree.body:
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) \
                        and _is_public(node.name) and ast.get_docstring(node) is None:
                    gaps.append(f"{rel}:{node.lineno}: public {type(node).__name__.lower()} {node.name} docstring missing")
            if package in CORE_METHOD_PACKAGES:
                for node in ast.walk(tree):
                    if not isinstance(node, ast.ClassDef) or not _is_public(node.name):
                        continue
                    for child in node.body:
                        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                                and _is_public(child.name) and not child.name.startswith("__") \
                                and ast.get_docstring(child) is None:
                            gaps.append(
                                f"{rel}:{child.lineno}: public method {node.name}.{child.name} docstring missing"
                            )
    # Module README contract: every directory that contains .py files needs a README.md.
    for package in PACKAGES:
        package_dir = root / package
        if not package_dir.is_dir():
            continue
        dirs = {p.parent for p in package_dir.rglob("*.py")}
        for directory in sorted(dirs):
            readme = directory / "README.md"
            rel_dir = directory.relative_to(root)
            if not readme.exists():
                gaps.append(f"{rel_dir}: README.md missing (module contract)")
            elif readme.stat().st_size == 0:
                gaps.append(f"{rel_dir}: README.md is empty")
    return gaps


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit public docstrings and module README contracts (Q2).")
    parser.add_argument("--list", action="store_true", help="print every gap")
    args = parser.parse_args(argv)
    gaps = collect_gaps()
    if gaps:
        print(f"docstring audit: FAILED ({len(gaps)} gaps)", file=sys.stderr)
        for gap in gaps if args.list else gaps[:20]:
            print(f"  {gap}", file=sys.stderr)
        return 1
    print("docstring audit: OK (public APIs documented; package README contracts present)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
