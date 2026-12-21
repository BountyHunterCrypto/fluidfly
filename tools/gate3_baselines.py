#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gate 3 R-track CI job: four-controller benchmark and eon/shiu parity."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.brain import (  # noqa: E402
    CONTROLLER_NAMES,
    format_benchmark_table,
    parity_check,
    run_benchmark,
    surrogate_graph,
)
from core.math import derive_stream  # noqa: E402


def main() -> int:
    reports = []
    for seed in (123, 321):
        report = run_benchmark(n_neurons=48, mean_degree=6.0, steps=40, seed=seed)
        reports.append(report)
        print(format_benchmark_table(report))
        print()
        results = report["results"]
        if tuple(results.keys()) != CONTROLLER_NAMES:
            print("ERROR: benchmark table is missing a mandatory controller column", file=sys.stderr)
            return 1
    g = surrogate_graph(48, 6.0, derive_stream(51, "parity"))
    parity = parity_check(g, steps=30, seed=7)
    print(f"eon-bridge vs shiu parity correlation: {parity['correlation']:.4f} "
          f"(shiu_spikes={parity['shiu_spikes']}, eon_spikes={parity['eon_spikes']})")
    if parity["correlation"] < 0.8:
        print("ERROR: parity correlation below 0.8 threshold", file=sys.stderr)
        return 1
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    payload = {"benchmarks": reports, "parity": parity}
    (artifacts / "gate3_baselines.json").write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                                                    encoding="utf-8")
    print("R-track baselines: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
