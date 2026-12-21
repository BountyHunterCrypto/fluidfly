#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cross-platform FLUIDFLY task runner.

Use this on systems without `make`:
    python scripts/ff.py test
    python scripts/ff.py demo
    python scripts/ff.py bundle --profile core
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(cmd: list[str], *, cwd: Path = ROOT, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    printable = " ".join(str(c) for c in cmd)
    print(f"\n$ {printable}", flush=True)
    proc = subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=capture)
    if capture:
        if proc.stdout:
            print(proc.stdout, end="")
        if proc.stderr:
            print(proc.stderr, end="", file=sys.stderr)
    if check and proc.returncode != 0:
        raise SystemExit(proc.returncode)
    return proc


def cmd_test(_args: argparse.Namespace) -> int:
    run([PY, "tools/check_core_purity.py"])
    run([PY, "tools/check_docstrings.py"])
    run([PY, "-m", "unittest", "discover", "-s", "tests", "-v"])
    run([PY, "tools/gate1_demo.py"])
    run([PY, "tools/gate3_demo.py"])
    run([PY, "tools/gate3_baselines.py"])
    run([PY, "tools/gate4_demo.py"])
    run([PY, "tools/gate5_demo.py"])
    run([PY, "tools/gate6_plugins_demo.py"])
    run([PY, "tools/bench_degradation.py"])
    run([PY, "scripts/gen_params_doc.py", "--check"])
    run([PY, "scripts/gen_api_doc.py", "--check"])
    run([PY, "scripts/size.py"])
    return 0


def cmd_binary(_args: argparse.Namespace) -> int:
    return run([PY, "scripts/build_binary.py"]).returncode


def cmd_native(_args: argparse.Namespace) -> int:
    run([PY, "scripts/build_native.py"])
    return run([PY, "scripts/smoke_native.py"]).returncode


def cmd_native_kernel(_args: argparse.Namespace) -> int:
    return run([PY, "scripts/build_fast_tracers.py"]).returncode


def cmd_coverage(_args: argparse.Namespace) -> int:
    return run([PY, "tools/coverage_check.py"]).returncode


def cmd_bench(_args: argparse.Namespace) -> int:
    return run([PY, "tools/bench_tracers.py"]).returncode


def cmd_demo(_args: argparse.Namespace) -> int:
    run([PY, "tools/gate1_demo.py"])
    run([PY, "tools/gate3_demo.py"])
    run([PY, "tools/gate4_demo.py"])
    run([PY, "tools/gate5_demo.py"])
    run([PY, "tools/gate6_plugins_demo.py"])
    return 0


def cmd_gate3(_args: argparse.Namespace) -> int:
    run([PY, "tools/gate3_demo.py"])
    run([PY, "tools/gate3_baselines.py"])
    return 0


def cmd_gate4(_args: argparse.Namespace) -> int:
    return run([PY, "tools/gate4_demo.py"]).returncode


def cmd_gate5(_args: argparse.Namespace) -> int:
    return run([PY, "tools/gate5_demo.py"]).returncode


def cmd_gate6(_args: argparse.Namespace) -> int:
    return run([PY, "tools/gate6_plugins_demo.py"]).returncode


def cmd_purity(_args: argparse.Namespace) -> int:
    return run([PY, "tools/check_core_purity.py"]).returncode


def cmd_size(args: argparse.Namespace) -> int:
    return run([PY, "scripts/size.py", *args.rest]).returncode


def cmd_clean_local(args: argparse.Namespace) -> int:
    return run([PY, "scripts/clean_local.py", *args.rest]).returncode


def cmd_docs(_args: argparse.Namespace) -> int:
    return run([PY, "scripts/gen_params_doc.py"]).returncode


def cmd_bundle(args: argparse.Namespace) -> int:
    return run([PY, "scripts/pull_core_bundle.py", *args.rest]).returncode


def cmd_fetch(args: argparse.Namespace) -> int:
    return run([PY, "data/fetch.py", *args.rest]).returncode


def cmd_compile(args: argparse.Namespace) -> int:
    return run([PY, "data/compile.py", *args.rest]).returncode


def cmd_verify(_args: argparse.Namespace) -> int:
    return run([PY, "data/fetch.py", "--verify-all", "--profile", "core", "--log", "logs/verify.log"]).returncode


def cmd_nightly(_args: argparse.Namespace) -> int:
    cache = ROOT / ".nightly-cache"
    report_path = ROOT / "artifacts" / "nightly-report.json"
    started = time.time()
    try:
        if cache.exists():
            shutil.rmtree(cache)
        run(
            [
                PY,
                "scripts/pull_core_bundle.py",
                "--profile",
                "core",
                "--skip-repos",
                "--dest",
                str(cache),
            ]
        )
        proc = run([PY, "tools/gate1_demo.py"], capture=True)
        metrics: dict[str, str] = {}
        for line in proc.stdout.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                metrics[key.strip()] = value.strip()
        bundle_manifest = cache / "BUNDLE_MANIFEST.json"
        bundle = json.loads(bundle_manifest.read_text(encoding="utf-8")) if bundle_manifest.exists() else {}
        report = {
            "kind": "fluidfly-nightly",
            "status": "ok",
            "elapsed_seconds": round(time.time() - started, 3),
            "metrics": metrics,
            "bundle_bytes": bundle.get("bundle_bytes"),
            "bundle_manifest_sha256": bundle.get("manifest_sha256"),
            "cache_pruned": True,
        }
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0
    finally:
        if cache.exists():
            shutil.rmtree(cache, ignore_errors=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="FLUIDFLY cross-platform task runner")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, func, needs_rest in [
        ("test", cmd_test, False),
        ("binary", cmd_binary, False),
        ("native", cmd_native, False),
        ("native-kernel", cmd_native_kernel, False),
        ("coverage", cmd_coverage, False),
        ("bench", cmd_bench, False),
        ("demo", cmd_demo, False),
        ("gate3", cmd_gate3, False),
        ("gate4", cmd_gate4, False),
        ("gate5", cmd_gate5, False),
        ("gate6", cmd_gate6, False),
        ("purity", cmd_purity, False),
        ("size", cmd_size, True),
        ("clean-local", cmd_clean_local, True),
        ("docs", cmd_docs, False),
        ("bundle", cmd_bundle, True),
        ("fetch", cmd_fetch, True),
        ("compile", cmd_compile, True),
        ("verify", cmd_verify, False),
        ("nightly", cmd_nightly, False),
    ]:
        p = sub.add_parser(name)
        if needs_rest:
            p.add_argument("rest", nargs=argparse.REMAINDER)
        p.set_defaults(func=func)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
