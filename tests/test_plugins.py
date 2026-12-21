# SPDX-License-Identifier: Apache-2.0
"""Gate 6 plugin tests (E3-E11): economy, items, genetics, power, reproduction,
extinction/refugia, novelty exploration."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.math import derive_stream  # noqa: E402
from plugins import economy, exploration, genetics, power, reproduction  # noqa: E402
from plugins import (  # noqa: E402
    FAUCETS,
    GENE_COUNT,
    HARD_COUNTERS,
    ITEM_CATALOG,
    OVERLAP_RULES,
    POWER_TRACKS,
    SINKS,
    WIRE_FORMAT,
    AntiIdleFarm,
    CarryingCapacity,
    CurrencyLedger,
    ExtinctionManager,
    Genome,
    Market,
    NoveltyExplorer,
    PleiotropyTable,
    PowerSystem,
    Refugia,
    apply_item_to_genome,
    by_id,
    catalog,
    mutation_kernel,
    overlap_force_terms,
    plasticity_cost,
    plasticity_step,
    random_genome,
    to_wire,
)


class EconomyTests(unittest.TestCase):
    def test_named_faucets_sinks_and_balance(self):
        ledger = CurrencyLedger()
        self.assertEqual(set(FAUCETS), {"forage", "delivery", "market_sale", "refugia_grant"})
        self.assertEqual(set(SINKS), {"metabolism", "market_purchase", "plasticity", "upkeep"})
        got = ledger.earn("forage", 2.0)
        self.assertAlmostEqual(got, 2.0)
        self.assertTrue(ledger.spend("metabolism", 0.5))
        self.assertAlmostEqual(ledger.balance, 1.5)
        self.assertFalse(ledger.spend("upkeep", 99.0))
        with self.assertRaises(ValueError):
            ledger.earn("unknown", 1.0)
        with self.assertRaises(ValueError):
            ledger.spend("unknown", 1.0)

    def test_anti_idle_farm_diminishes_repeated_same_context_claims(self):
        ledger = CurrencyLedger(anti_idle=AntiIdleFarm(window_ticks=10, decay=0.5, floor=0.125))
        a = ledger.earn("forage", 1.0, context="cell_1", tick=0)
        b = ledger.earn("forage", 1.0, context="cell_1", tick=1)
        c = ledger.earn("forage", 1.0, context="cell_1", tick=2)
        d = ledger.earn("forage", 1.0, context="cell_2", tick=3)
        self.assertAlmostEqual(a, 1.0)
        self.assertAlmostEqual(b, 0.5)
        self.assertAlmostEqual(c, 0.25)
        self.assertAlmostEqual(d, 1.0)
        # After the window, the same context resets to full value.
        e = ledger.earn("forage", 1.0, context="cell_1", tick=20)
        self.assertAlmostEqual(e, 1.0)

    def test_market_buy_spends_currency_and_edits_genome(self):
        rng = derive_stream(3, "plugins")
        genome = random_genome(rng)
        ledger = CurrencyLedger(balance=10.0)
        market = Market()
        item = catalog()[0]
        new_genome, wire = market.buy(ledger, genome, item.item_id, tick=5)
        self.assertNotEqual(new_genome, genome)
        self.assertAlmostEqual(ledger.balance, 10.0 - item.cost)
        self.assertEqual(ledger.sinks["market_purchase"], item.cost)
        self.assertEqual(wire["wire_format"], WIRE_FORMAT)
        self.assertEqual(len(market.trades), 1)
        poor = CurrencyLedger(balance=0.0)
        with self.assertRaises(ValueError):
            market.buy(poor, genome, item.item_id)


class ItemTests(unittest.TestCase):
    def test_catalog_has_40_force_terms_wire_format_and_overlap_rules(self):
        self.assertEqual(len(ITEM_CATALOG), 40)
        self.assertEqual(len({i.item_id for i in ITEM_CATALOG}), 40)
        self.assertEqual(set(OVERLAP_RULES), {"additive", "max", "replace"})
        for item in ITEM_CATALOG:
            self.assertEqual(set(item.force_term), {"kind", "axis", "magnitude"})
            wire = to_wire(item)
            self.assertEqual(wire["wire_format"], WIRE_FORMAT)
            self.assertIn(wire["overlap_rule"], OVERLAP_RULES)
            self.assertIs(by_id(item.item_id), item)

    def test_overlap_force_terms_additive_max_replace(self):
        terms = [
            {"wire_format": WIRE_FORMAT, "force_term": {"kind": "thrust", "axis": "x", "magnitude": 0.1},
             "overlap_rule": "additive"},
            {"wire_format": WIRE_FORMAT, "force_term": {"kind": "thrust", "axis": "x", "magnitude": 0.2},
             "overlap_rule": "additive"},
            {"wire_format": WIRE_FORMAT, "force_term": {"kind": "drag", "axis": "y", "magnitude": 0.3},
             "overlap_rule": "max"},
            {"wire_format": WIRE_FORMAT, "force_term": {"kind": "drag", "axis": "y", "magnitude": 0.1},
             "overlap_rule": "max"},
            {"wire_format": WIRE_FORMAT, "force_term": {"kind": "lift", "axis": "z", "magnitude": 0.4},
             "overlap_rule": "replace"},
            {"wire_format": WIRE_FORMAT, "force_term": {"kind": "lift", "axis": "z", "magnitude": 0.2},
             "overlap_rule": "replace"},
        ]
        out = {(t["kind"], t["axis"]): t["magnitude"] for t in overlap_force_terms(terms)}
        self.assertAlmostEqual(out[("thrust", "x")], 0.3)
        self.assertAlmostEqual(out[("drag", "y")], 0.3)
        self.assertAlmostEqual(out[("lift", "z")], 0.2)

    def test_item_pickup_edits_genome_no_inventory(self):
        rng = derive_stream(5, "items")
        genome = random_genome(rng)
        item = ITEM_CATALOG[7]
        new_genome = apply_item_to_genome(genome, item)
        self.assertNotEqual(new_genome, genome)
        self.assertFalse(hasattr(new_genome, "inventory"))
        changed = [i for i, (a, b) in enumerate(zip(genome.genes, new_genome.genes)) if a != b]
        self.assertEqual(changed, [item.gene_index])


class GeneticsTests(unittest.TestCase):
    def test_100_random_genomes_roundtrip_and_mutation_bounds(self):
        rng = derive_stream(11, "genetics")
        for _ in range(100):
            g = random_genome(rng)
            self.assertEqual(len(g.genes), GENE_COUNT)
            self.assertEqual(Genome.from_dict(g.to_dict()), g)
            rate, sigma = mutation_kernel(rng, 0.3, 0.1)
            child = g.mutate(rng, rate=rate, sigma=sigma)
            self.assertTrue(all(0.0 <= v <= 1.0 for v in child.genes))

    def test_ranges_reject_out_of_range(self):
        with self.assertRaises(ValueError):
            Genome(tuple([1.5] + [0.5] * (GENE_COUNT - 1)))
        with self.assertRaises(ValueError):
            Genome(tuple([0.5] * (GENE_COUNT - 1)))
        custom = tuple((0.0, 2.0) for _ in range(GENE_COUNT))
        g = Genome(tuple([1.5] * GENE_COUNT), custom)
        self.assertEqual(Genome.from_dict(g.to_dict()), g)

    def test_pleiotropy_many_to_many(self):
        table = PleiotropyTable()
        self.assertGreaterEqual(len(table.genes_for_trait("speed")), 2)
        multi = [g for g in range(GENE_COUNT) if len(table.effects(g)) >= 2]
        self.assertGreaterEqual(len(multi), 3)
        rng = derive_stream(12, "pleio")
        traits = random_genome(rng).traits(table)
        self.assertEqual(set(traits), {"size", "speed", "metabolism", "digestion", "sense",
                                       "aggression", "social", "caution", "plasticity_rate", "fecundity"})

    def test_plasticity_cost_scales_with_delta_not_level(self):
        rng = derive_stream(13, "plastic")
        g = random_genome(rng)
        target = tuple(1.0 for _ in range(GENE_COUNT))
        g1, cost1 = plasticity_step(g, target, rate=0.05, cost_coeff=1.0)
        self.assertGreater(cost1, 0.0)
        # A second step with the same delta magnitude (remaining gap may differ);
        # direct cost function proves delta scaling.
        self.assertAlmostEqual(plasticity_cost([0.05] * 40, 1.0), 2.0)
        self.assertAlmostEqual(plasticity_cost([0.5] * 40, 1.0), 20.0)
        self.assertAlmostEqual(plasticity_cost([0.0] * 40, 1.0), 0.0)
        # Same delta costs the same even if the expression level is high.
        g_hi = Genome(tuple([0.9] * GENE_COUNT))
        g_lo = Genome(tuple([0.1] * GENE_COUNT))
        _, c_hi = plasticity_step(g_hi, tuple([0.8] * GENE_COUNT), rate=0.1, cost_coeff=1.0)
        _, c_lo = plasticity_step(g_lo, tuple([0.0] * GENE_COUNT), rate=0.1, cost_coeff=1.0)
        self.assertAlmostEqual(c_hi, c_lo)


class PowerTests(unittest.TestCase):
    def test_five_tracks_each_with_hard_counter(self):
        self.assertEqual(len(POWER_TRACKS), 5)
        self.assertEqual(set(HARD_COUNTERS), set(POWER_TRACKS))
        system = PowerSystem(counter_threshold=3)
        for track in POWER_TRACKS:
            system.increment(track, 5)
            self.assertEqual(system.effective_level(track), 5)
            system.apply_counter(track, 2)
            self.assertFalse(system.is_countered(track))
            self.assertEqual(system.effective_level(track), 5)
            system.apply_counter(track, 1)
            self.assertTrue(system.is_countered(track))
            self.assertEqual(system.effective_level(track), 0)


class ReproductionExtinctionTests(unittest.TestCase):
    def test_carrying_capacity_is_soft_no_hard_cap(self):
        cap = CarryingCapacity(capacity=10, floor_probability=0.05)
        self.assertEqual(cap.birth_probability(0), 1.0)
        self.assertGreater(cap.birth_probability(10), 0.0)
        self.assertGreaterEqual(cap.birth_probability(10), 0.05)
        self.assertGreater(cap.birth_probability(50), 0.0)
        self.assertLess(cap.birth_probability(50), cap.birth_probability(5))
        rng = derive_stream(21, "repro")
        births_above = sum(1 for _ in range(200) if cap.should_reproduce(rng, 10, 2.0, 1.0))
        self.assertGreater(births_above, 0)
        self.assertLess(births_above, 200)

    def test_extinction_and_refugia_reseed_semantics(self):
        rng = derive_stream(22, "refugia")
        g = random_genome(rng)
        refugia = Refugia(capacity=2)
        self.assertTrue(refugia.store(g))
        self.assertTrue(refugia.store(g))
        self.assertFalse(refugia.store(g))
        mgr = ExtinctionManager(refugia)
        mgr.update_population("clade_a", 0)
        self.assertTrue(mgr.clade("clade_a").extinct)
        # Refugia reseed an extinct clade and clear one stored genome.
        seeded = mgr.reseed_if_extinct("clade_a", count=1)
        self.assertEqual(len(seeded), 1)
        self.assertFalse(mgr.clade("clade_a").extinct)
        self.assertEqual(mgr.clade("clade_a").population, 1)
        self.assertEqual(len(refugia), 1)
        # With refugia empty, an extinct clade stays extinct (no resurrection).
        refugia.take_for_reseed(1)
        mgr.update_population("clade_b", 0)
        self.assertEqual(mgr.reseed_if_extinct("clade_b"), [])
        self.assertTrue(mgr.clade("clade_b").extinct)


class ExplorationTests(unittest.TestCase):
    def test_novelty_driven_choice_no_hardcoded_waypoints(self):
        rng = derive_stream(31, "explore")
        exp = NoveltyExplorer(8, 8)
        self.assertEqual(exp.novelty(2, 2), 1.0)
        for _ in range(5):
            exp.observe(2, 2)
        self.assertLess(exp.novelty(2, 2), 1.0)
        self.assertEqual(exp.novelty(3, 2), 1.0)
        neighbors = [(2, 2), (3, 2)]
        picks = [exp.choose_neighbor(2, 2, neighbors, rng) for _ in range(50)]
        self.assertGreater(picks.count((3, 2)), picks.count((2, 2)))
        # Determinism with the same stream seed.
        a = NoveltyExplorer(4, 4); b = NoveltyExplorer(4, 4)
        ra, rb = derive_stream(32, "e"), derive_stream(32, "e")
        seq_a = [a.choose_neighbor(1, 1, [(1, 2), (2, 1), (0, 1)], ra) for _ in range(10)]
        seq_b = [b.choose_neighbor(1, 1, [(1, 2), (2, 1), (0, 1)], rb) for _ in range(10)]
        self.assertEqual(seq_a, seq_b)


if __name__ == "__main__":
    unittest.main()
