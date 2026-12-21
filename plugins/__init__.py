# SPDX-License-Identifier: Apache-2.0
"""Optional FLUIDFLY plugins (Gate 6).

Core never imports this package; the engine boots and runs with ``plugins/``
absent. Plugins depend on core public APIs at most and may be enabled by an
adapter or host outside core.
"""
from .economy import AntiIdleFarm, CurrencyLedger, FAUCETS, SINKS, Market, MarketTrade
from .exploration import NoveltyExplorer
from .genetics import (
    GENE_COUNT,
    GENE_RANGES,
    Genome,
    PleiotropyTable,
    mutation_kernel,
    plasticity_cost,
    plasticity_step,
    random_genome,
)
from .items import (
    ITEM_CATALOG,
    OVERLAP_RULES,
    WIRE_FORMAT,
    ItemSpec,
    apply_item_to_genome,
    by_id,
    catalog,
    overlap_force_terms,
    to_wire,
)
from .power import HARD_COUNTERS, POWER_TRACKS, PowerSystem, PowerTrack
from .reproduction import CarryingCapacity, CladeState, ExtinctionManager, Refugia

__all__ = [
    "AntiIdleFarm", "CurrencyLedger", "FAUCETS", "SINKS", "Market", "MarketTrade",
    "NoveltyExplorer",
    "GENE_COUNT", "GENE_RANGES", "Genome", "PleiotropyTable", "mutation_kernel",
    "plasticity_cost", "plasticity_step", "random_genome",
    "ITEM_CATALOG", "OVERLAP_RULES", "WIRE_FORMAT", "ItemSpec",
    "apply_item_to_genome", "by_id", "catalog", "overlap_force_terms", "to_wire",
    "HARD_COUNTERS", "POWER_TRACKS", "PowerSystem", "PowerTrack",
    "CarryingCapacity", "CladeState", "ExtinctionManager", "Refugia",
]
