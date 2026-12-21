# SPDX-License-Identifier: Apache-2.0
"""Gate 3 baseline tests (GATES R1-R5)."""
from __future__ import annotations

import unittest
from pathlib import Path

from core.brain import (
    CONTROLLER_NAMES,
    MLPController,
    format_benchmark_table,
    parity_check,
    run_benchmark,
    surrogate_graph,
)
from core.math import derive_stream

ROOT = Path(__file__).resolve().parent.parent


class BaselineTests(unittest.TestCase):
    def test_four_controllers_and_equal_parameter_mlp(self):
        report = run_benchmark(n_neurons=48, mean_degree=6.0, steps=30, seed=123)
        self.assertEqual(tuple(report["results"].keys()), CONTROLLER_NAMES)
        for name in CONTROLLER_NAMES:
            r = report["results"][name]
            self.assertIn("score", r)
            self.assertIn("spikes", r)
            self.assertIn("param_count", r)
            self.assertGreaterEqual(r["score"], 0.0)
            self.assertLessEqual(r["score"], 1.0)
        # MLP parameter count equals the connectome graph's synapse count.
        self.assertEqual(report["results"]["mlp"]["param_count"], report["nnz"])
        self.assertEqual(report["results"]["connectome"]["param_count"], report["nnz"])

    def test_table_reports_all_four_and_marks_losses(self):
        report = run_benchmark(n_neurons=48, mean_degree=6.0, steps=30, seed=123)
        table = format_benchmark_table(report)
        for name in CONTROLLER_NAMES:
            self.assertIn(name, table)
        connectome_line = [ln for ln in table.splitlines() if ln.startswith("connectome")][0]
        self.assertEqual("LOSS" in connectome_line, bool(report["connectome_loss"]))
        # Force a synthetic loss to prove the marker is emitted by the formatter.
        fake = dict(report)
        fake["connectome_loss"] = True
        fake["results"] = {k: dict(v) for k, v in report["results"].items()}
        fake["results"]["connectome"]["score"] = 0.0
        fake["results"]["shuffled"]["score"] = 0.5
        table2 = format_benchmark_table(fake)
        self.assertIn("LOSS", table2)
        line2 = [ln for ln in table2.splitlines() if ln.startswith("connectome")][0]
        self.assertIn("LOSS", line2)

    def test_shuffled_wiring_ab_is_reproducible_and_runs(self):
        a = run_benchmark(n_neurons=32, mean_degree=4.0, steps=20, seed=77)
        b = run_benchmark(n_neurons=32, mean_degree=4.0, steps=20, seed=77)
        self.assertEqual(a["results"], b["results"])
        self.assertIn("shuffled", a["results"])
        self.assertGreater(a["results"]["shuffled"]["spikes"], 0)

    def test_parity_correlation(self):
        g = surrogate_graph(48, 6.0, derive_stream(51, "parity"))
        result = parity_check(g, steps=30, seed=7)
        self.assertGreater(result["correlation"], 0.8)

    def test_mlp_controller_parameter_count_exact(self):
        g = surrogate_graph(32, 4.0, derive_stream(52, "mlp"))
        mlp = MLPController(32, g.nnz, derive_stream(53, "mlp-rng"))
        self.assertEqual(mlp.param_count, g.nnz)
        self.assertEqual(len(mlp.spike_counts()), 32)
        with self.assertRaises(ValueError):
            MLPController(32, 1, derive_stream(54, "mlp-rng"))

    def test_baselines_ci_job_declared(self):
        workflow = (ROOT / ".github" / "workflows" / "pr.yml").read_text(encoding="utf-8")
        self.assertIn("baselines", workflow)
        tool = ROOT / "tools" / "gate3_baselines.py"
        self.assertTrue(tool.exists(), "tools/gate3_baselines.py missing")


if __name__ == "__main__":
    unittest.main()
