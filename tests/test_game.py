# SPDX-License-Identifier: Apache-2.0
"""Gate 5 creature-sim adapter tests: genome, market, plasticity, determinism."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.game import Creature, CreatureSim, Genome, Market, Player, Terrain, apply_plasticity  # noqa: E402
from adapters.game.creature_sim import (  # noqa: E402
    ECONOMY_FAUCETS,
    ECONOMY_SINKS,
    POWER_TRACKS,
    anti_idle_factor,
    apply_overlap,
    counter_pressure,
)
from core.math import derive_stream  # noqa: E402

PARAMS = ROOT / "params" / "fluidfly-1.0.json"


class GenomeTests(unittest.TestCase):
    def test_random_genome_roundtrips_and_mutation_stays_in_bounds(self):
        rng = derive_stream(7, "game-test")
        for _ in range(100):
            g = Genome.random(rng)
            self.assertEqual(len(g.genes), 40)
            self.assertEqual(Genome.from_dict(g.to_dict()), g)
            child = g.mutate(rng, rate=0.5, sigma=0.2)
            self.assertTrue(all(0.0 <= v <= 1.0 for v in child.genes))

    def test_invalid_genomes_rejected(self):
        with self.assertRaises(ValueError):
            Genome(tuple([0.5] * 39))
        with self.assertRaises(ValueError):
            Genome(tuple([1.5] + [0.5] * 39))
        with self.assertRaises(ValueError):
            Genome(tuple([float("nan")] + [0.5] * 39))


class MarketPlasticityTests(unittest.TestCase):
    def _creature(self, currency=0.0, energy=1.0):
        g = Genome(tuple([0.5] * 40))
        return Creature(0, g, 0, 0, energy=energy, currency=currency, behavior=(0.0,) * 6)

    def test_market_buy_edits_gene_and_charges_currency(self):
        market = Market()
        c = self._creature(currency=5.0)
        before = c.genome.genes[1]
        self.assertTrue(market.buy(c, "flagella"))
        self.assertAlmostEqual(c.currency, 4.0)
        self.assertGreater(c.genome.genes[1], before)
        self.assertFalse(hasattr(c, "upgrades"))  # genome edit, not inventory count
        self.assertEqual(market.trades, 1)
        poor = self._creature(currency=0.0)
        self.assertFalse(market.buy(poor, "flagella"))

    def test_plasticity_cost_scales_with_delta_not_level(self):
        c = self._creature(energy=2.0)
        cost1 = apply_plasticity(c, (0.1,) * 6, rate=0.1, cost_coeff=1.0)
        self.assertAlmostEqual(cost1, 0.6, places=12)
        self.assertAlmostEqual(c.behavior[0], 0.1, places=12)
        # Same delta again costs the same even though the expression level changed.
        cost2 = apply_plasticity(c, (0.2,) * 6, rate=0.1, cost_coeff=1.0)
        self.assertAlmostEqual(cost2, cost1, places=12)
        self.assertAlmostEqual(c.plasticity_spent, cost1 + cost2, places=12)
        # Zero delta is free.
        self.assertEqual(apply_plasticity(c, c.behavior, rate=0.1, cost_coeff=1.0), 0.0)


class CreatureSimTests(unittest.TestCase):
    def test_twin_runs_are_deterministic_and_seed_sensitive(self):
        a = CreatureSim(PARAMS, seed=42, terrain_size=10, initial_population=6, carrying_capacity=12)
        b = CreatureSim(PARAMS, seed=42, terrain_size=10, initial_population=6, carrying_capacity=12)
        c = CreatureSim(PARAMS, seed=43, terrain_size=10, initial_population=6, carrying_capacity=12)
        ma = a.run(30)
        mb = b.run(30)
        mc = c.run(30)
        self.assertEqual(ma, mb)
        self.assertEqual([x.to_dict() for x in a.creatures], [x.to_dict() for x in b.creatures])
        self.assertNotEqual([x.to_dict() for x in a.creatures], [x.to_dict() for x in c.creatures])

    def test_carrying_capacity_exploration_and_plasticity(self):
        sim = CreatureSim(PARAMS, seed=7, terrain_size=10, initial_population=6, carrying_capacity=10)
        for _ in range(80):
            sim.step()
        m = sim.metrics()
        self.assertGreater(m["explored_fraction"], 0.0)
        self.assertGreater(m["births"], 0)
        self.assertLess(m["remaining_resource"], sim.terrain.size * sim.terrain.size * 1.2)
        self.assertGreaterEqual(m["plasticity_spent"], 0.0)

    def test_economy_faucets_sinks_and_anti_idle_rule(self):
        self.assertIn("forage", ECONOMY_FAUCETS)
        self.assertIn("market_purchase", ECONOMY_SINKS)
        self.assertIn("metabolic_upkeep", ECONOMY_SINKS)
        self.assertEqual(anti_idle_factor(0), 1.0)
        self.assertLess(anti_idle_factor(2), anti_idle_factor(0))
        self.assertGreaterEqual(anti_idle_factor(100), 0.1)
        with self.assertRaises(ValueError):
            anti_idle_factor(-1)

    def test_items_are_force_terms_with_wire_format_and_overlap(self):
        for item in Market.ITEMS:
            wf = item.wire_format()
            self.assertEqual(wf["v"], "fluidfly-item-v1")
            self.assertEqual(set(wf), {"v", "id", "force", "overlap", "genome", "cost", "track"})
            self.assertIn(wf["overlap"], {"additive", "max", "replace"})
            self.assertEqual(len(wf["force"]["vector"]), 3)
        active = {}
        apply_overlap(active, "thrust", (1.0, 2.0, 0.0), "additive")
        apply_overlap(active, "thrust", (0.5, -1.0, 0.0), "additive")
        self.assertEqual(active["thrust"], (1.5, 1.0, 0.0))
        apply_overlap(active, "thrust", (0.2, 0.2, 0.2), "max")
        self.assertEqual(active["thrust"], (1.5, 1.0, 0.2))
        apply_overlap(active, "thrust", (0.0, 0.0, 0.0), "replace")
        self.assertEqual(active["thrust"], (0.0, 0.0, 0.0))
        with self.assertRaises(ValueError):
            apply_overlap(active, "x", (1.0, 0.0, 0.0), "magic")
        # Every market item maps to one of the five power tracks.
        self.assertTrue({it.track for it in Market.ITEMS} <= set(POWER_TRACKS))

    def test_five_power_tracks_have_hard_counters(self):
        self.assertEqual(len(POWER_TRACKS), 5)
        for name, spec in POWER_TRACKS.items():
            self.assertIn("counter", spec)
            self.assertTrue(spec["counter"])
            self.assertTrue(spec["description"])
        g = Genome(tuple([0.9] * 40))
        c = Creature(0, g, 0, 0)
        pressure = counter_pressure(c)
        self.assertEqual(set(pressure), set(POWER_TRACKS))
        self.assertTrue(all(v > 0.0 for v in pressure.values()))

    def test_soft_carrying_capacity_has_no_hard_cap(self):
        sim = CreatureSim(PARAMS, seed=5, terrain_size=8, initial_population=8, carrying_capacity=4)
        self.assertGreater(sim.birth_probability(4), 0.0)
        self.assertGreater(sim.birth_probability(20), 0.0)
        self.assertLess(sim.birth_probability(20), sim.birth_probability(0))

    def test_novelty_driven_exploration(self):
        sim = CreatureSim(PARAMS, seed=11, terrain_size=10, initial_population=4, carrying_capacity=8)
        sim.run(40)
        m = sim.metrics()
        self.assertGreater(sim.novelty_calls, 0)
        self.assertGreater(m["explored_fraction"], 0.0)
        self.assertTrue(hasattr(sim, "explorer"))

    def test_extinction_refugia_and_clade_at_zero(self):
        sim = CreatureSim(PARAMS, seed=3, terrain_size=8, initial_population=2, carrying_capacity=4)
        for c in sim.creatures:
            c.energy = -1.0
        sim.step()
        self.assertEqual(len(sim.alive()), 0)
        self.assertTrue(sim.extinct)
        self.assertEqual(sim.extinction_events, 1)
        self.assertEqual(len(sim.refugia), 2)
        self.assertGreaterEqual(sim.metrics()["refugia"], 2)
        restored = sim.reseed_from_refugia(2)
        self.assertEqual(restored, 2)
        self.assertFalse(sim.extinct)
        self.assertEqual(len(sim.alive()), 2)

    def test_terrain_resources_and_obstacles(self):
        rng = derive_stream(1, "terrain")
        t = Terrain(8, rng, obstacle_rate=0.1)
        x, y = next((x, y) for y in range(8) for x in range(8) if t.passable(x, y))
        before = t.resource_at(x, y)
        taken = t.consume(x, y, 0.1)
        self.assertLessEqual(taken, before)
        self.assertAlmostEqual(t.resource_at(x, y), before - taken)


if __name__ == "__main__":
    unittest.main()
