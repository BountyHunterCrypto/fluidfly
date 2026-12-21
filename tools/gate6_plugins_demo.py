#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gate 6 plugin proof: E1-E11 economy, genetics, evolution, exploration.

Runs entirely offline against ``plugins/`` with deterministic RNG streams.
Core purity is checked separately by ``tools/check_core_purity.py``; here we
also assert that no core module imports ``plugins`` (E1).
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.math import derive_stream  # noqa: E402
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
    catalog,
    overlap_force_terms,
    plasticity_cost,
    plasticity_step,
    random_genome,
    to_wire,
)


def core_imports_plugins() -> list[str]:
    offenders = []
    for path in sorted((ROOT / "core").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            if any(name == "plugins" or name.startswith("plugins.") for name in names):
                offenders.append(str(path.relative_to(ROOT)))
    return offenders


def main() -> int:
    print("FLUIDFLY Gate 6 plugin demo (E1-E11)")
    offenders = core_imports_plugins()
    if offenders:
        print(f"  E1 FAIL: core imports plugins: {offenders}")
        return 1
    print("  E1 core boots without plugins: OK (no core module imports plugins)")

    rng = derive_stream(6001, "gate6-plugins")

    # E3: named faucets, named sinks, anti-idle-farm diminishing returns.
    ledger = CurrencyLedger(anti_idle=AntiIdleFarm(window_ticks=10, decay=0.5, floor=0.125))
    first = ledger.earn("forage", 1.0, context="cell_a", tick=0)
    second = ledger.earn("forage", 1.0, context="cell_a", tick=1)
    assert set(FAUCETS) == {"forage", "delivery", "market_sale", "refugia_grant"}
    assert set(SINKS) == {"metabolism", "market_purchase", "plasticity", "upkeep"}
    assert first == 1.0 and abs(second - 0.5) < 1e-12
    assert ledger.spend("upkeep", 0.25)
    print(f"  E3 faucets={len(FAUCETS)} sinks={len(SINKS)} anti-idle second claim={second:.3f}")

    # E4: every item is a force term with wire format and overlap rule.
    assert len(ITEM_CATALOG) == 40
    assert set(OVERLAP_RULES) == {"additive", "max", "replace"}
    wires = [to_wire(item) for item in ITEM_CATALOG]
    assert all(w["wire_format"] == WIRE_FORMAT for w in wires)
    sample = [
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
    combined = {(t["kind"], t["axis"]): t["magnitude"] for t in overlap_force_terms(sample)}
    assert abs(combined[("thrust", "x")] - 0.3) < 1e-12
    assert abs(combined[("drag", "y")] - 0.3) < 1e-12
    assert abs(combined[("lift", "z")] - 0.2) < 1e-12
    print(f"  E4 items={len(ITEM_CATALOG)} wire={WIRE_FORMAT} overlap={','.join(OVERLAP_RULES)}")

    # E5: plasticity cost scales with delta, not expression level.
    high = Genome(tuple([0.9] * GENE_COUNT))
    low = Genome(tuple([0.1] * GENE_COUNT))
    _, cost_high = plasticity_step(high, tuple([0.8] * GENE_COUNT), rate=0.1, cost_coeff=1.0)
    _, cost_low = plasticity_step(low, tuple([0.0] * GENE_COUNT), rate=0.1, cost_coeff=1.0)
    assert abs(cost_high - cost_low) < 1e-12
    assert abs(plasticity_cost([0.05] * 40, 1.0) - 2.0) < 1e-12
    print(f"  E5 equal-delta cost high={cost_high:.3f} low={cost_low:.3f} (level-independent)")

    # E6: carrying capacity is soft with a positive floor, never a hard cap.
    cap = CarryingCapacity(capacity=10, floor_probability=0.05)
    probs = [cap.birth_probability(n) for n in (0, 5, 10, 50, 500)]
    assert probs[0] == 1.0
    assert all(p > 0.0 for p in probs)
    assert probs[3] < probs[1]
    print(f"  E6 birth prob n=0/5/10/50/500: {[round(p, 4) for p in probs]} (floor > 0)")

    # E7: five power tracks each have a hard counter.
    assert len(POWER_TRACKS) == 5 and set(HARD_COUNTERS) == set(POWER_TRACKS)
    powers = PowerSystem(counter_threshold=3)
    for name in POWER_TRACKS:
        powers.increment(name, 4)
        powers.apply_counter(name, 3)
        assert powers.is_countered(name) and powers.effective_level(name) == 0
    print(f"  E7 tracks={len(POWER_TRACKS)} counters={','.join(HARD_COUNTERS[t] for t in POWER_TRACKS)}")

    # E8: novelty-driven exploration with no hardcoded waypoints.
    explorer = NoveltyExplorer(8, 8)
    for _ in range(5):
        explorer.observe(2, 2)
    assert explorer.novelty(2, 2) < explorer.novelty(3, 2)
    picks = [explorer.choose_neighbor(2, 2, [(2, 2), (3, 2)], rng) for _ in range(100)]
    assert picks.count((3, 2)) > picks.count((2, 2))
    print(f"  E8 novelty(visited)={explorer.novelty(2, 2):.3f} novelty(fresh)={explorer.novelty(3, 2):.3f}")

    # E9: item pickup edits one gene; there is no inventory count.
    genome = random_genome(rng)
    item = catalog()[9]
    edited = apply_item_to_genome(genome, item)
    changed = [i for i, (a, b) in enumerate(zip(genome.genes, edited.genes)) if a != b]
    assert changed == [item.gene_index]
    assert not hasattr(edited, "inventory")
    market = Market()
    market_ledger = CurrencyLedger(balance=100.0)
    bought, wire = market.buy(market_ledger, genome, item.item_id, tick=7)
    assert bought != genome and wire["wire_format"] == WIRE_FORMAT
    print(f"  E9 pickup edits gene {item.gene_index} delta={item.delta} no inventory; market trade cost={item.cost}")

    # E10: 100 random valid genomes round-trip and mutate in bounds.
    table = PleiotropyTable()
    for _ in range(100):
        g = random_genome(rng)
        assert Genome.from_dict(g.to_dict()) == g
        child = g.mutate(rng, rate=0.25, sigma=0.1)
        assert all(0.0 <= v <= 1.0 for v in child.genes)
        traits = g.traits(table)
        assert len(traits) == 10
    print("  E10 100 random genomes round-trip, mutate in bounds, 10 pleiotropic traits")

    # E11: clade-at-zero is explicit extinction; only refugia can reseed.
    refugia = Refugia(capacity=2)
    assert refugia.store(random_genome(rng))
    manager = ExtinctionManager(refugia)
    manager.update_population("clade_a", 0)
    assert manager.clade("clade_a").extinct
    reseeded = manager.reseed_if_extinct("clade_a", count=1)
    assert len(reseeded) == 1 and not manager.clade("clade_a").extinct
    manager.update_population("clade_b", 0)
    assert manager.reseed_if_extinct("clade_b") == [] and manager.clade("clade_b").extinct
    print("  E11 zero -> extinct; refugia reseed works; empty refugia leaves clade extinct")

    print("GATE 6 PLUGINS OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
