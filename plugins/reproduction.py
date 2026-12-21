# SPDX-License-Identifier: Apache-2.0
"""Reproduction, carrying capacity, refugia, and extinction plugin (Gate 6).

Carrying capacity is a soft birth probability with a positive floor: there is
no hard cap. Extinction/refugia semantics are explicit: a clade at zero is
extinct unless refugia hold stored genomes, in which case a reseed event is the
only way back; there is no spontaneous resurrection.

Optional plugin: core never imports this package.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .genetics import Genome

__all__ = ["CarryingCapacity", "Refugia", "ExtinctionManager", "CladeState"]


class CarryingCapacity:
    """Soft logistic carrying capacity with a positive floor (no hard cap)."""

    def __init__(self, capacity: int, floor_probability: float = 0.05):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValueError("capacity must be an integer >= 1")
        if not (0.0 < floor_probability <= 1.0):
            raise ValueError("floor_probability must be in (0, 1]")
        self.capacity = int(capacity)
        self.floor_probability = float(floor_probability)

    def birth_probability(self, population: int) -> float:
        if not isinstance(population, int) or isinstance(population, bool) or population < 0:
            raise ValueError("population must be a non-negative integer")
        if population == 0:
            return 1.0
        logistic = 1.0 / (1.0 + math.exp((population - self.capacity) / max(1.0, 0.25 * self.capacity)))
        return max(self.floor_probability, min(1.0, logistic))

    def should_reproduce(self, rng: Any, population: int, energy: float,
                         energy_threshold: float) -> bool:
        if not hasattr(rng, "next_f64"):
            raise TypeError("rng must provide next_f64()")
        if energy < energy_threshold:
            return False
        return rng.next_f64() < self.birth_probability(population)

    def state_dict(self) -> Dict[str, Any]:
        return {"capacity": self.capacity, "floor_probability": self.floor_probability}


class Refugia:
    """Bounded store of genomes that can reseed an extinct clade."""

    def __init__(self, capacity: int = 8):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise ValueError("capacity must be an integer >= 1")
        self.capacity = int(capacity)
        self._genomes: List[Genome] = []

    def store(self, genome: Genome) -> bool:
        if not isinstance(genome, Genome):
            raise TypeError("genome must be a plugins.genetics.Genome")
        if len(self._genomes) >= self.capacity:
            return False
        self._genomes.append(genome)
        return True

    def genomes(self) -> Tuple[Genome, ...]:
        return tuple(self._genomes)

    def __len__(self) -> int:
        return len(self._genomes)

    def take_for_reseed(self, count: int = 1) -> List[Genome]:
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError("count must be >= 0")
        take = self._genomes[:count]
        self._genomes = self._genomes[count:]
        return list(take)

    def state_dict(self) -> Dict[str, Any]:
        return {"capacity": self.capacity, "genomes": [g.to_dict() for g in self._genomes]}


@dataclass
class CladeState:
    """Population state of one clade, including extinction and reseed count."""

    name: str
    population: int = 0
    extinct: bool = False
    reseeds: int = 0


class ExtinctionManager:
    """Explicit clade-at-zero behavior with refugia reseeding."""

    def __init__(self, refugia: Optional[Refugia] = None):
        self.refugia = refugia if refugia is not None else Refugia()
        self.clades: Dict[str, CladeState] = {}

    def clade(self, name: str) -> CladeState:
        if name not in self.clades:
            self.clades[name] = CladeState(name=name)
        return self.clades[name]

    def update_population(self, name: str, population: int) -> CladeState:
        if not isinstance(population, int) or isinstance(population, bool) or population < 0:
            raise ValueError("population must be a non-negative integer")
        state = self.clade(name)
        state.population = population
        if population == 0:
            state.extinct = True
        elif population > 0:
            state.extinct = False
        return state

    def reseed_if_extinct(self, name: str, count: int = 1) -> List[Genome]:
        """Reseed only from refugia; returns [] when no refugia genomes exist."""
        state = self.clade(name)
        if state.population > 0:
            return []
        genomes = self.refugia.take_for_reseed(count)
        if genomes:
            state.population = len(genomes)
            state.extinct = False
            state.reseeds += 1
        else:
            state.extinct = True
        return genomes

    def state_dict(self) -> Dict[str, Any]:
        return {
            "clades": {name: {"population": c.population, "extinct": c.extinct, "reseeds": c.reseeds}
                       for name, c in sorted(self.clades.items())},
            "refugia": self.refugia.state_dict(),
        }
