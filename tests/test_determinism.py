# SPDX-License-Identifier: Apache-2.0
"""Gate 1 determinism proof: same seed on an empty grid -> identical bytes."""
import dataclasses
import unittest
from pathlib import Path

from core.config import load_config
from core.field import ScalarGrid
from core.sim import Engine

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


class DeterminismTests(unittest.TestCase):
    def test_two_runs_seed_42_identical_event_log_and_state(self):
        cfg = load_config(PARAMS)
        a = Engine(cfg)
        a.run(1000)
        b = Engine(cfg)
        b.run(1000)
        self.assertEqual(a.events.to_bytes(), b.events.to_bytes())
        self.assertEqual(a.log_hash(), b.log_hash())
        self.assertEqual(a.state_hash(), b.state_hash())
        self.assertEqual(a.state_dict(), b.state_dict())
        # run_start + field_tick every tick + sample every 10 ticks (rest grid: no rendezvous)
        self.assertEqual(len(a.events), 1 + 1000 + 100)
        self.assertEqual(a.tick, 1000)

    def test_different_seed_changes_log_and_state(self):
        cfg = load_config(PARAMS)
        other = dataclasses.replace(cfg, seed=43)
        a, b = Engine(cfg), Engine(other)
        a.run(100)
        b.run(100)
        self.assertNotEqual(a.events.to_bytes(), b.events.to_bytes())
        self.assertNotEqual(a.state_hash(), b.state_hash())

    def test_default_run_uses_max_ticks(self):
        cfg = load_config(PARAMS)
        e = Engine(cfg)
        e.run()
        self.assertEqual(e.tick, cfg.time.max_ticks)

    def test_negative_ticks_rejected(self):
        cfg = load_config(PARAMS)
        with self.assertRaises(ValueError):
            Engine(cfg).run(-1)


class GridTests(unittest.TestCase):
    def test_empty_grid_mass_and_serialization(self):
        g = ScalarGrid.zeros(4, 3, 2, 1.0)
        self.assertEqual(len(g), 24)
        self.assertEqual(g.total(), 0.0)
        self.assertEqual(len(g.to_bytes()), 24 * 8)
        c = g.copy()
        c.values[0] = 1.5
        self.assertEqual(g.values[0], 0.0)
        self.assertEqual(c.total(), 1.5)

    def test_invalid_grid_arguments_fail(self):
        with self.assertRaises(ValueError):
            ScalarGrid.zeros(0, 2, 2, 1.0)
        with self.assertRaises(ValueError):
            ScalarGrid.zeros(2, 2, 2, 0.0)
        with self.assertRaises(ValueError):
            ScalarGrid(2, 2, 2, 1.0, [0.0] * 7)
        with self.assertRaises(ValueError):
            ScalarGrid(1, 1, 1, 1.0, [float("nan")])


if __name__ == "__main__":
    unittest.main()
