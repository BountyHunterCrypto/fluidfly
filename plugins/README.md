# plugins/ — optional economy, genetics, evolution, and exploration (Gate 6)

**Contract:** optional modules. `core/` never imports `plugins/`; the engine
boots and runs with this directory absent. Plugins may import core public APIs
but are not required by core.

**Must never:** be required by core; introduce a core import of plugin code;
mutate core state behind the engine's back.

## Modules

| Module | Contract |
|---|---|
| `genetics.py` | `Genome`: 40 genes with explicit ranges; `random`, `mutate`, `with_gene`, `to_dict`/`from_dict`; `PleiotropyTable` many-to-many gene→trait effects; `plasticity_cost` = `coeff * sum(|delta|)` (delta-scaled, not level-scaled); `plasticity_step` returns `(new_genome, cost)`. |
| `items.py` | 40-item `ITEM_CATALOG`; every `ItemSpec` has a `force_term` (`kind`, `axis`, `magnitude`), `overlap_rule` (`additive`/`max`/`replace`), canonical `fluidfly-item-v1` wire format via `to_wire`; `overlap_force_terms`; `apply_item_to_genome` edits one gene (no inventory count). |
| `economy.py` | `CurrencyLedger` with named `FAUCETS` (`forage`, `delivery`, `market_sale`, `refugia_grant`) and `SINKS` (`metabolism`, `market_purchase`, `plasticity`, `upkeep`); `AntiIdleFarm` diminishing returns per faucet/context within a tick window with a floor; `Market` with 40 items, `buy(ledger, genome, item_id)` spends currency via `market_purchase` and returns `(new_genome, wire_term)`. |
| `power.py` | Five `POWER_TRACKS` (`locomotion`, `foraging`, `defense`, `social`, `cognition`), each with a named `HARD_COUNTERS` track (`entanglement`, `starvation`, `predation`, `isolation`, `overload`); counter at threshold disables the track (`effective_level == 0`); `PowerSystem` manages all five. |
| `reproduction.py` | `CarryingCapacity` soft logistic birth probability with positive floor (no hard cap); `Refugia` bounded genome store; `ExtinctionManager` explicit clade-at-zero semantics: zero population marks extinct; only refugia can reseed; no spontaneous resurrection. |
| `exploration.py` | `NoveltyExplorer` visit-count memory, `novelty(x,y) = 1/(1+visits)`, weighted neighbor choice by novelty (no hardcoded waypoints). |

## Tests and proof

`tests/test_plugins.py` (14 tests) covers E3-E11: faucets/sinks/anti-idle,
40 force-term items/wire/overlap, delta-scaled plasticity, soft carrying
capacity, five power tracks + hard counters, novelty exploration,
item→genome edit, 100 random genome round-trips, extinction/refugia.
`tools/gate6_plugins_demo.py` runs the same E1-E11 checklist and prints
`GATE 6 PLUGINS OK`; run it with `python scripts/ff.py gate6`.

The creature-sim adapter (`adapters/game/creature_sim.py`) embeds its own
minimal E3-E11 contracts for a self-contained front-end; the plugin package is
the reusable host-side layer. Neither is imported by `core/`.
