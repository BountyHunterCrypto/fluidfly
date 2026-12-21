# SPDX-License-Identifier: Apache-2.0
"""Genetics plugin (Gate 6): 40 genes, ranges, mutation kernel, pleiotropy,
and plasticity whose cost scales with delta rather than expression level.

Optional plugin: core never imports this package. Accepts any RNG object with
``next_f64`` / ``next_gauss`` (e.g. ``core.math.PCG64``).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Sequence, Tuple

__all__ = [
    "GENE_COUNT", "GENE_RANGES", "PleiotropyTable", "Genome",
    "random_genome", "mutation_kernel", "plasticity_cost", "plasticity_step",
]

GENE_COUNT = 40
GENE_RANGES: Tuple[Tuple[float, float], ...] = tuple((0.0, 1.0) for _ in range(GENE_COUNT))

TRAITS = ("size", "speed", "metabolism", "digestion", "sense", "aggression",
          "social", "caution", "plasticity_rate", "fecundity")


class PleiotropyTable:
    """Many-to-many map from gene index to trait effects."""

    def __init__(self, table: Mapping[int, Sequence[Tuple[str, float]]] | None = None):
        self._table: Dict[int, Tuple[Tuple[str, float], ...]] = {}
        if table is None:
            table = self._default_table()
        for gene, effects in table.items():
            if not isinstance(gene, int) or isinstance(gene, bool) or not (0 <= gene < GENE_COUNT):
                raise ValueError(f"gene index out of range: {gene!r}")
            clean = []
            for trait, coeff in effects:
                if trait not in TRAITS:
                    raise ValueError(f"unknown trait {trait!r}")
                if not isinstance(coeff, (int, float)) or isinstance(coeff, bool) or not math.isfinite(float(coeff)):
                    raise ValueError("pleiotropy coefficient must be finite")
                clean.append((trait, float(coeff)))
            self._table[gene] = tuple(clean)

    @staticmethod
    def _default_table() -> Dict[int, Sequence[Tuple[str, float]]]:
        table: Dict[int, Sequence[Tuple[str, float]]] = {}
        # Every trait is affected by several genes, and several genes affect
        # more than one trait (true pleiotropy).
        for i, trait in enumerate(TRAITS):
            table.setdefault(i, [])
            table[i] = list(table[i]) + [(trait, 1.0)]
        table.setdefault(0, []); table[0] = list(table[0]) + [("metabolism", 0.5)]
        table.setdefault(1, []); table[1] = list(table[1]) + [("size", 0.4)]
        table.setdefault(2, []); table[2] = list(table[2]) + [("speed", -0.3)]
        table.setdefault(3, []); table[3] = list(table[3]) + [("fecundity", 0.5)]
        table.setdefault(4, []); table[4] = list(table[4]) + [("caution", 0.3)]
        table.setdefault(5, []); table[5] = list(table[5]) + [("aggression", 0.5), ("social", -0.2)]
        table.setdefault(10, []); table[10] = list(table[10]) + [("speed", 0.6), ("caution", -0.2)]
        table.setdefault(11, []); table[11] = list(table[11]) + [("aggression", 0.4), ("social", 0.2)]
        table.setdefault(12, []); table[12] = list(table[12]) + [("social", 0.6)]
        table.setdefault(13, []); table[13] = list(table[13]) + [("caution", 0.6)]
        table.setdefault(14, []); table[14] = list(table[14]) + [("plasticity_rate", 0.7), ("metabolism", 0.2)]
        table.setdefault(15, []); table[15] = list(table[15]) + [("fecundity", 0.6), ("metabolism", 0.2)]
        return table

    def effects(self, gene_index: int) -> Tuple[Tuple[str, float], ...]:
        return self._table.get(gene_index, ())

    def traits(self, genes: Sequence[float]) -> Dict[str, float]:
        if len(genes) != GENE_COUNT:
            raise ValueError("expected 40 genes")
        totals: Dict[str, float] = {t: 0.0 for t in TRAITS}
        for idx, value in enumerate(genes):
            for trait, coeff in self._table.get(idx, ()):
                totals[trait] += coeff * float(value)
        return totals

    def genes_for_trait(self, trait: str) -> Tuple[int, ...]:
        if trait not in TRAITS:
            raise ValueError(f"unknown trait {trait!r}")
        return tuple(sorted(g for g, effects in self._table.items() if any(t == trait for t, _ in effects)))


DEFAULT_PLEIOTROPY = PleiotropyTable()


@dataclass(frozen=True)
class Genome:
    """40 genes with explicit ranges; immutable and round-trip safe."""

    genes: Tuple[float, ...]
    ranges: Tuple[Tuple[float, float], ...] = GENE_RANGES

    def __post_init__(self) -> None:
        if len(self.genes) != GENE_COUNT:
            raise ValueError(f"genome must have {GENE_COUNT} genes")
        if len(self.ranges) != GENE_COUNT:
            raise ValueError("ranges must have one (lo, hi) pair per gene")
        for i, (value, (lo, hi)) in enumerate(zip(self.genes, self.ranges)):
            if not isinstance(value, (int, float)) or isinstance(value, bool) \
                    or not math.isfinite(float(value)) or not (lo <= float(value) <= hi):
                raise ValueError(f"gene {i}={value!r} outside [{lo}, {hi}]")

    @classmethod
    def random(cls, rng: Any, ranges: Sequence[Tuple[float, float]] = GENE_RANGES) -> "Genome":
        _check_rng(rng)
        r = tuple((float(lo), float(hi)) for lo, hi in ranges)
        if len(r) != GENE_COUNT:
            raise ValueError("ranges must have 40 pairs")
        genes = []
        for lo, hi in r:
            if not (math.isfinite(lo) and math.isfinite(hi) and lo < hi):
                raise ValueError("gene range must be finite with lo < hi")
            genes.append(lo + (hi - lo) * rng.next_f64())
        return cls(tuple(genes), r)

    def mutate(self, rng: Any, rate: float = 0.1, sigma: float = 0.05) -> "Genome":
        _check_rng(rng)
        if not (0.0 <= rate <= 1.0) or not math.isfinite(float(sigma)) or sigma < 0.0:
            raise ValueError("rate must be in [0,1] and sigma >= 0")
        genes = list(self.genes)
        for i, (lo, hi) in enumerate(self.ranges):
            if rng.next_f64() < rate:
                genes[i] = min(hi, max(lo, genes[i] + sigma * (hi - lo) * rng.next_gauss()))
        return Genome(tuple(genes), self.ranges)

    def with_gene(self, index: int, delta: float) -> "Genome":
        if not isinstance(index, int) or isinstance(index, bool) or not (0 <= index < GENE_COUNT):
            raise ValueError("gene index out of range")
        if not math.isfinite(float(delta)):
            raise ValueError("delta must be finite")
        lo, hi = self.ranges[index]
        genes = list(self.genes)
        genes[index] = min(hi, max(lo, genes[index] + float(delta)))
        return Genome(tuple(genes), self.ranges)

    def traits(self, table: PleiotropyTable = DEFAULT_PLEIOTROPY) -> Dict[str, float]:
        return table.traits(self.genes)

    def to_dict(self) -> Dict[str, Any]:
        return {"genes": list(self.genes), "ranges": [list(r) for r in self.ranges]}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Genome":
        genes = tuple(float(v) for v in data["genes"])
        ranges = tuple((float(r[0]), float(r[1])) for r in data.get("ranges", GENE_RANGES))
        return cls(genes, ranges)


def _check_rng(rng: Any) -> None:
    if not hasattr(rng, "next_f64") or not hasattr(rng, "next_gauss"):
        raise TypeError("rng must provide next_f64() and next_gauss()")


def random_genome(rng: Any) -> Genome:
    """Draw a valid genome uniformly from the gene ranges using ``rng``."""
    return Genome.random(rng)


def mutation_kernel(rng: Any, rate: float = 0.1, sigma: float = 0.05) -> Tuple[float, float]:
    """Return validated (rate, sigma) parameters for a mutation pass."""
    _check_rng(rng)
    if not (0.0 <= rate <= 1.0) or sigma < 0.0:
        raise ValueError("rate must be in [0,1] and sigma >= 0")
    return float(rate), float(sigma)


def plasticity_cost(delta: Sequence[float], cost_coeff: float = 1.0) -> float:
    """Cost proportional to the total absolute expression change, not level."""
    if cost_coeff < 0.0 or not math.isfinite(float(cost_coeff)):
        raise ValueError("cost_coeff must be finite and >= 0")
    total = 0.0
    for d in delta:
        if not math.isfinite(float(d)):
            raise ValueError("delta entries must be finite")
        total += abs(float(d))
    return float(cost_coeff) * total


def plasticity_step(genome: Genome, target_genes: Sequence[float], *, rate: float,
                    cost_coeff: float = 1.0) -> Tuple[Genome, float]:
    """Drift genes toward ``target_genes`` by at most ``rate`` per gene.

    Returns ``(new_genome, cost)``. Cost is ``cost_coeff * sum(|delta|)``.
    """
    if len(target_genes) != GENE_COUNT:
        raise ValueError("target_genes must have 40 entries")
    if rate < 0.0 or not math.isfinite(float(rate)):
        raise ValueError("rate must be finite and >= 0")
    deltas: List[float] = []
    for cur, target, (lo, hi) in zip(genome.genes, target_genes, genome.ranges):
        if not math.isfinite(float(target)):
            raise ValueError("target genes must be finite")
        d = float(target) - cur
        if d > rate:
            d = rate
        elif d < -rate:
            d = -rate
        new_value = min(hi, max(lo, cur + d))
        deltas.append(new_value - cur)
    cost = plasticity_cost(deltas, cost_coeff)
    return Genome(tuple(cur + d for cur, d in zip(genome.genes, deltas)), genome.ranges), cost
