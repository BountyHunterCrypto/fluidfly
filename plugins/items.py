# SPDX-License-Identifier: Apache-2.0
"""Items plugin (Gate 6): 40-item catalog where every item is a force term with
a canonical wire format, an overlap rule, and a genome edit on pickup.

Optional plugin: core never imports this package.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

from .genetics import GENE_COUNT, Genome

__all__ = [
    "WIRE_FORMAT", "OVERLAP_RULES", "ItemSpec", "ITEM_CATALOG",
    "catalog", "by_id", "to_wire", "overlap_force_terms", "apply_item_to_genome",
]

WIRE_FORMAT = "fluidfly-item-v1"
OVERLAP_RULES = ("additive", "max", "replace")

_FORCE_KINDS = ("thrust", "drag", "lift", "torque", "attract", "repel", "viscosity_shift", "pressure_bias")
_AXES = ("x", "y", "z", "yaw")
_OVERLAP = ("additive", "max", "replace")


@dataclass(frozen=True)
class ItemSpec:
    """One market item: a force term, overlap rule, and genome edit."""

    item_id: str
    name: str
    cost: float
    force_term: Dict[str, Any]
    overlap_rule: str
    gene_index: int
    delta: float

    def __post_init__(self) -> None:
        if self.overlap_rule not in OVERLAP_RULES:
            raise ValueError(f"overlap_rule must be one of {OVERLAP_RULES}")
        if not (0 <= self.gene_index < GENE_COUNT):
            raise ValueError("gene_index out of range")
        if self.cost < 0.0:
            raise ValueError("cost must be >= 0")
        term = self.force_term
        if not isinstance(term, dict) or "kind" not in term or "axis" not in term or "magnitude" not in term:
            raise ValueError("force_term must contain kind, axis, magnitude")
        if term["kind"] not in _FORCE_KINDS or term["axis"] not in _AXES:
            raise ValueError("invalid force term kind/axis")


def _build_catalog() -> Tuple[ItemSpec, ...]:
    items: List[ItemSpec] = []
    for i in range(40):
        kind = _FORCE_KINDS[i % len(_FORCE_KINDS)]
        axis = _AXES[(i // len(_FORCE_KINDS)) % len(_AXES)]
        tier = 1 + (i // 8)
        items.append(ItemSpec(
            item_id=f"item_{i:02d}",
            name=f"{kind}_{axis}_t{tier}",
            cost=round(0.5 + 0.25 * tier + 0.05 * (i % 8), 4),
            force_term={"kind": kind, "axis": axis, "magnitude": round(0.05 * tier, 4)},
            overlap_rule=_OVERLAP[i % len(_OVERLAP)],
            gene_index=i % GENE_COUNT,
            delta=round(0.02 + 0.005 * (i % 7), 4),
        ))
    return tuple(items)


ITEM_CATALOG: Tuple[ItemSpec, ...] = _build_catalog()


def catalog() -> Tuple[ItemSpec, ...]:
    """Return the 40-item force-term catalog."""
    return ITEM_CATALOG


def by_id(item_id: str) -> ItemSpec:
    """Look up a catalog item by id; raises ``KeyError`` when unknown."""
    for item in ITEM_CATALOG:
        if item.item_id == item_id:
            return item
    raise KeyError(f"unknown item {item_id!r}")


def to_wire(item: ItemSpec) -> Dict[str, Any]:
    """Canonical ``fluidfly-item-v1`` wire representation."""
    return {
        "wire_format": WIRE_FORMAT,
        "item_id": item.item_id,
        "name": item.name,
        "cost": float(item.cost),
        "force_term": dict(item.force_term),
        "overlap_rule": item.overlap_rule,
        "gene_index": item.gene_index,
        "delta": float(item.delta),
    }


def overlap_force_terms(terms: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Combine force terms by (kind, axis) using each term's overlap rule.

    - ``additive``: magnitudes sum.
    - ``max``: largest magnitude wins.
    - ``replace``: last term wins.
    """
    combined: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for raw in terms:
        if "wire_format" in raw:
            term = raw["force_term"]
            rule = raw["overlap_rule"]
        else:
            term = raw
            rule = raw.get("overlap_rule", "additive")
        if rule not in OVERLAP_RULES:
            raise ValueError(f"unknown overlap rule {rule!r}")
        key = (str(term["kind"]), str(term["axis"]))
        magnitude = float(term["magnitude"])
        if key not in combined:
            combined[key] = {"kind": key[0], "axis": key[1], "magnitude": magnitude, "rule": rule}
        else:
            cur = combined[key]
            if rule == "additive":
                cur["magnitude"] += magnitude
            elif rule == "max":
                cur["magnitude"] = max(cur["magnitude"], magnitude)
            else:  # replace
                cur["magnitude"] = magnitude
            cur["rule"] = rule
    return [combined[k] for k in sorted(combined)]


def apply_item_to_genome(genome: Genome, item: ItemSpec) -> Genome:
    """Item pickup edits one gene; there is no inventory count."""
    if not isinstance(genome, Genome):
        raise TypeError("genome must be a plugins.genetics.Genome")
    if not isinstance(item, ItemSpec):
        raise TypeError("item must be an ItemSpec")
    return genome.with_gene(item.gene_index, item.delta)
