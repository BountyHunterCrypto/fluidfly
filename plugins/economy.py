# SPDX-License-Identifier: Apache-2.0
"""Economy plugin (Gate 6): named currency faucets/sinks, anti-idle-farm rules,
and a 40-item force-term market that edits genomes on purchase.

Optional plugin: core never imports this package.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Tuple

from .genetics import Genome
from .items import ITEM_CATALOG, ItemSpec, apply_item_to_genome, by_id, to_wire

__all__ = [
    "FAUCETS", "SINKS", "AntiIdleFarm", "CurrencyLedger", "Market", "MarketTrade",
]

FAUCETS = ("forage", "delivery", "market_sale", "refugia_grant")
SINKS = ("metabolism", "market_purchase", "plasticity", "upkeep")


@dataclass
class MarketTrade:
    """Record of one market purchase that edited a genome."""

    tick: int
    item_id: str
    cost: float
    gene_index: int
    delta: float


class AntiIdleFarm:
    """Diminishing returns for repeatedly claiming the same faucet context."""

    def __init__(self, window_ticks: int = 20, decay: float = 0.5, floor: float = 0.125):
        if window_ticks < 1 or not (0.0 < decay <= 1.0) or not (0.0 <= floor <= 1.0):
            raise ValueError("invalid anti-idle-farm parameters")
        self.window_ticks = int(window_ticks)
        self.decay = float(decay)
        self.floor = float(floor)
        self._claims: Dict[Tuple[str, str], Tuple[int, int]] = {}

    def multiplier(self, faucet: str, context: str, tick: int) -> float:
        key = (faucet, str(context))
        if key not in self._claims:
            return 1.0
        last_tick, repeats = self._claims[key]
        if tick - last_tick > self.window_ticks:
            return 1.0
        return max(self.floor, self.decay ** repeats)

    def record(self, faucet: str, context: str, tick: int) -> None:
        key = (faucet, str(context))
        if key in self._claims:
            last_tick, repeats = self._claims[key]
            if tick - last_tick <= self.window_ticks:
                self._claims[key] = (tick, repeats + 1)
            else:
                self._claims[key] = (tick, 1)
        else:
            self._claims[key] = (tick, 1)

    def state_dict(self) -> Dict[str, Any]:
        return {"window_ticks": self.window_ticks, "decay": self.decay, "floor": self.floor,
                "claims": {f"{k[0]}|{k[1]}": list(v) for k, v in sorted(self._claims.items())}}


class CurrencyLedger:
    """Per-agent balance with named faucets, named sinks, and history counters."""

    def __init__(self, balance: float = 0.0, anti_idle: Optional[AntiIdleFarm] = None):
        if not isinstance(balance, (int, float)) or isinstance(balance, bool) \
                or not math.isfinite(float(balance)) or balance < 0.0:
            raise ValueError("balance must be finite and >= 0")
        self.balance = float(balance)
        self.faucets: Dict[str, float] = {name: 0.0 for name in FAUCETS}
        self.sinks: Dict[str, float] = {name: 0.0 for name in SINKS}
        self.anti_idle = anti_idle if anti_idle is not None else AntiIdleFarm()

    def earn(self, faucet: str, amount: float, *, context: str = "default", tick: int = 0) -> float:
        if faucet not in FAUCETS:
            raise ValueError(f"unknown faucet {faucet!r}; expected one of {FAUCETS}")
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) \
                or not math.isfinite(float(amount)) or amount < 0.0:
            raise ValueError("faucet amount must be finite and >= 0")
        mult = self.anti_idle.multiplier(faucet, context, tick)
        granted = float(amount) * mult
        self.balance += granted
        self.faucets[faucet] += granted
        self.anti_idle.record(faucet, context, tick)
        return granted

    def spend(self, sink: str, amount: float) -> bool:
        if sink not in SINKS:
            raise ValueError(f"unknown sink {sink!r}; expected one of {SINKS}")
        if not isinstance(amount, (int, float)) or isinstance(amount, bool) \
                or not math.isfinite(float(amount)) or amount < 0.0:
            raise ValueError("sink amount must be finite and >= 0")
        if self.balance < float(amount):
            return False
        self.balance -= float(amount)
        self.sinks[sink] += float(amount)
        return True

    def state_dict(self) -> Dict[str, Any]:
        return {"balance": self.balance, "faucets": dict(self.faucets), "sinks": dict(self.sinks),
                "anti_idle": self.anti_idle.state_dict()}


class Market:
    """40-item force-term market. Buying edits the genome; no inventory count."""

    def __init__(self, catalog: Tuple[ItemSpec, ...] = ITEM_CATALOG):
        if len(catalog) != 40:
            raise ValueError("market catalog must contain 40 items")
        self._catalog = tuple(catalog)
        self.trades: List[MarketTrade] = []

    def items(self) -> Tuple[ItemSpec, ...]:
        return self._catalog

    def buy(self, ledger: CurrencyLedger, genome: Genome, item_id: str, *, tick: int = 0) -> Tuple[Genome, Dict[str, Any]]:
        item = by_id(item_id)
        if not ledger.spend("market_purchase", item.cost):
            raise ValueError(f"insufficient currency for {item_id}: need {item.cost}, have {ledger.balance}")
        new_genome = apply_item_to_genome(genome, item)
        self.trades.append(MarketTrade(tick, item.item_id, item.cost, item.gene_index, item.delta))
        return new_genome, to_wire(item)

    def state_dict(self) -> Dict[str, Any]:
        return {"trades": [{"tick": t.tick, "item_id": t.item_id, "cost": t.cost,
                            "gene_index": t.gene_index, "delta": t.delta} for t in self.trades]}
