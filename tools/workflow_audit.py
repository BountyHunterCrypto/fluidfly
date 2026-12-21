#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Q5 audit: six workflows green on main for 5 consecutive runs.

Uses the GitHub CLI (`gh`) to list completed workflow runs on `main`, or reads
a saved JSON list with `--from-json FILE` for offline tests/reports.
Exit 0 only when every required workflow has at least 5 consecutive successful
completed runs at the head of its main-branch history.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REQUIRED_WORKFLOWS = ("ci", "pr", "nightly", "verify", "docs", "release")
STREAK = 5
DEFAULT_REPO = "BountyHunterCrypto/fluidfly"


def evaluate(runs: list[dict[str, Any]], required: tuple[str, ...] = REQUIRED_WORKFLOWS,
             streak: int = STREAK) -> tuple[bool, dict[str, dict[str, Any]]]:
    """Return (all_pass, per-workflow report) for completed runs in chronological order."""
    report: dict[str, dict[str, Any]] = {}
    for workflow in required:
        history = [
            run for run in runs
            if run.get("name") == workflow
            and run.get("status") == "completed"
            and run.get("headBranch", "main") == "main"
        ]
        history.sort(key=lambda r: r.get("createdAt", ""))
        tail = history[-streak:]
        conclusions = [run.get("conclusion") for run in tail]
        passed = len(tail) == streak and all(c == "success" for c in conclusions)
        report[workflow] = {
            "passed": passed,
            "observed": len(history),
            "last_conclusions": conclusions,
            "last_urls": [run.get("url", "") for run in tail],
        }
    return all(entry["passed"] for entry in report.values()), report


def fetch_runs(repo: str, limit: int = 200) -> list[dict[str, Any]]:
    cmd = [
        "gh", "run", "list", "--repo", repo, "--branch", "main", "--limit", str(limit),
        "--json", "name,status,conclusion,headSha,createdAt,url,event,headBranch",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError(f"gh run list failed: {proc.stderr.strip() or proc.stdout.strip()}")
    return json.loads(proc.stdout)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Q5: 5 consecutive green runs of six workflows on main.")
    parser.add_argument("--repo", default=DEFAULT_REPO)
    parser.add_argument("--from-json", default=None, help="read run list JSON instead of calling gh")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)
    try:
        runs = json.loads(Path(args.from_json).read_text(encoding="utf-8")) if args.from_json \
            else fetch_runs(args.repo)
    except Exception as exc:
        print(f"workflow audit error: {exc}", file=sys.stderr)
        return 2
    ok, report = evaluate(runs)
    if args.json:
        print(json.dumps({"passed": ok, "report": report}, indent=2, sort_keys=True))
    else:
        print(f"Q5 workflow audit (last {STREAK} completed main runs per workflow)")
        for name in REQUIRED_WORKFLOWS:
            entry = report[name]
            mark = "PASS" if entry["passed"] else "PARTIAL"
            print(f"  {name:8s} {mark:7s} observed={entry['observed']:3d} last={entry['last_conclusions']}")
        print("Q5 OK: all six workflows have 5 consecutive green runs" if ok
              else "Q5 NOT YET: see docs/SIGN_OFFS.md section 4")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
