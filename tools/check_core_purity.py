#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Core purity gate: core may import only allowed stdlib and core modules.

Checks ``core/manifest.json`` (dependencies must be empty) and every ``*.py``
file under ``core/`` with an AST import scan. Relative imports that escape the
``core`` package are rejected. Exits non-zero on any violation.
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import List, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent


def _resolve_relative(package_parts: List[str], level: int, module: str | None) -> List[str]:
    keep = len(package_parts) - (level - 1)
    if keep < 0:
        return []
    parts = list(package_parts[:keep])
    if module:
        parts.extend(module.split("."))
    return parts


def _check_import(rel: str, lineno: int, top: str, allowed: set, forbidden: Tuple[str, ...],
                  violations: List[str]) -> None:
    if top == "core":
        return
    if top in allowed:
        return
    if any(top == p or top.startswith(p + ".") for p in forbidden):
        violations.append(f"{rel}:{lineno}: forbidden import '{top}'")
    else:
        violations.append(f"{rel}:{lineno}: import '{top}' is not in core/manifest.json allowed_external_imports")


def check_core(repo_root: Path) -> Tuple[int, List[str]]:
    """Return ``(files_scanned, violations)`` for the repository at ``repo_root``."""
    root = Path(repo_root) / "core"
    manifest_path = root / "manifest.json"
    violations: List[str] = []
    if not manifest_path.exists():
        return 0, ["core/manifest.json: missing"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return 0, [f"core/manifest.json: cannot parse: {exc}"]

    deps = manifest.get("dependencies", None)
    if deps != []:
        violations.append(f"core/manifest.json: dependencies must be [], found {deps!r}")
    allowed = set(manifest.get("allowed_external_imports", []))
    if not allowed:
        violations.append("core/manifest.json: allowed_external_imports must be non-empty")
    forbidden = tuple(manifest.get("forbidden_import_prefixes", []))

    files = sorted(root.rglob("*.py"))
    for path in files:
        rel = path.relative_to(repo_root).as_posix()
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
        except SyntaxError as exc:
            violations.append(f"{rel}: syntax error: {exc}")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    _check_import(rel, node.lineno, top, allowed, forbidden, violations)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    pkg = list(path.parent.relative_to(repo_root).parts)
                    resolved = _resolve_relative(pkg, node.level, node.module)
                    if not resolved or resolved[0] != "core":
                        violations.append(
                            f"{rel}:{node.lineno}: relative import escapes core package")
                    continue
                if node.module is None:
                    continue
                top = node.module.split(".")[0]
                _check_import(rel, node.lineno, top, allowed, forbidden, violations)
    return len(files), violations


def main(argv=None) -> int:
    repo_root = Path(argv[1]).resolve() if argv and len(argv) > 1 else REPO_ROOT
    count, violations = check_core(repo_root)
    if violations:
        print(f"core purity: FAILED ({len(violations)} violation(s), {count} files scanned)")
        for v in violations:
            print(f"  - {v}")
        return 1
    print(f"core purity: OK ({count} files scanned, zero forbidden imports)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
