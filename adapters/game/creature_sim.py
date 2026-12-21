# SPDX-License-Identifier: Apache-2.0
"""Creature-sim adapter (front-end d): dinosaur tracers with bodies, genomes,
metabolism, a market for upgrades, terrain exploration, and player-driven
expression drift with a plasticity cost.

Everything lives in adapters/game and uses only core public APIs. No core file
is edited for this front-end.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adapters.common import load_adapter_config  # noqa: E402
from core.brain import SparseKC  # noqa: E402
from core.math import PCG64, derive_stream  # noqa: E402
from core.sim import Engine  # noqa: E402

DEFAULT_CONFIG = ROOT / "params" / "fluidfly-1.0.json"
GENE_COUNT = 40
BEHAVIOR_DIM = 6
DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

# E7: five power tracks, each with a named hard counter applied every tick.
POWER_TRACKS: Dict[str, Dict[str, str]] = {
    "speed": {"counter": "viscous_drag", "description": "movement energy cost scales with speed squared"},
    "armor": {"counter": "armor_upkeep", "description": "body mass raises baseline metabolic drain"},
    "metabolism": {"counter": "thermal_leak", "description": "high efficiency pays a fixed thermal leak"},
    "foraging": {"counter": "satiation", "description": "repeated foraging in one cell has diminishing returns"},
    "cognition": {"counter": "neural_upkeep", "description": "sense/plasticity capacity costs energy per tick"},
}

# E3: named currency faucets and sinks plus the anti-idle-farm rule.
ECONOMY_FAUCETS: Tuple[str, ...] = ("forage",)
ECONOMY_SINKS: Tuple[str, ...] = ("market_purchase", "metabolic_upkeep")


def counter_pressure(creature: "Creature") -> Dict[str, float]:
    """E7: per-track counter cost in energy per tick."""
    g = creature.genome
    return {
        "speed": 0.004 * g.speed * g.speed,
        "armor": 0.003 * g.size,
        "metabolism": 0.002 * (1.0 - g.genes[2]),
        "foraging": 0.002 * g.digestion,
        "cognition": 0.0015 * g.sense,
    }


def anti_idle_factor(streak: int) -> float:
    """E3: diminishing returns for staying on the same cell (anti-idle-farm)."""
    if streak < 0:
        raise ValueError("streak must be >= 0")
    return max(0.1, 1.0 - 0.15 * streak)


def apply_overlap(active: Dict[str, Tuple[float, float, float]], name: str,
                  vector: Tuple[float, float, float], rule: str) -> Dict[str, Tuple[float, float, float]]:
    """E4: apply an item force term under its overlap rule."""
    old = active.get(name, (0.0, 0.0, 0.0))
    if rule == "additive":
        active[name] = (old[0] + vector[0], old[1] + vector[1], old[2] + vector[2])
    elif rule == "max":
        active[name] = (max(old[0], vector[0]), max(old[1], vector[1]), max(old[2], vector[2]))
    elif rule == "replace":
        active[name] = vector
    else:
        raise ValueError(f"unknown overlap rule {rule!r}")
    return active


@dataclass(frozen=True)
class Genome:
    """40 genes in [0, 1]; traits are derived from gene expression."""

    genes: Tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.genes) != GENE_COUNT:
            raise ValueError(f"genome must have {GENE_COUNT} genes")
        for i, g in enumerate(self.genes):
            if not isinstance(g, (int, float)) or isinstance(g, bool) or not math.isfinite(float(g)) \
                    or not (0.0 <= float(g) <= 1.0):
                raise ValueError(f"gene {i} must be finite in [0, 1], got {g!r}")

    @classmethod
    def random(cls, rng: PCG64) -> "Genome":
        if not isinstance(rng, PCG64):
            raise TypeError("rng must be a core.math.PCG64 stream")
        return cls(tuple(rng.next_f64() for _ in range(GENE_COUNT)))

    def mutate(self, rng: PCG64, rate: float = 0.1, sigma: float = 0.05) -> "Genome":
        if not (0.0 <= rate <= 1.0) or sigma < 0.0:
            raise ValueError("rate must be in [0,1] and sigma >= 0")
        genes = list(self.genes)
        for i in range(GENE_COUNT):
            if rng.next_f64() < rate:
                genes[i] = min(1.0, max(0.0, genes[i] + sigma * rng.next_gauss()))
        return Genome(tuple(genes))

    @property
    def size(self) -> float:
        return 0.5 + 1.5 * self.genes[0]

    @property
    def speed(self) -> float:
        return 0.4 + 0.9 * self.genes[1]

    @property
    def metabolism(self) -> float:
        return 0.015 + 0.05 * self.genes[2]

    @property
    def digestion(self) -> float:
        return 0.5 + 1.0 * self.genes[3]

    @property
    def sense(self) -> float:
        return 1.0 + 2.0 * self.genes[4]

    @property
    def behavior(self) -> Tuple[float, ...]:
        return tuple(self.genes[10 + i] for i in range(BEHAVIOR_DIM))

    def to_dict(self) -> Dict[str, Any]:
        return {"genes": list(self.genes)}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Genome":
        return cls(tuple(float(v) for v in data["genes"]))


@dataclass
class Creature:
    """A dinosaur tracer with a body, metabolism, genome, and expression state."""

    creature_id: int
    genome: Genome
    x: int
    y: int
    heading: int = 0
    energy: float = 1.0
    currency: float = 0.0
    age: int = 0
    alive: bool = True
    behavior: Tuple[float, ...] = field(default_factory=lambda: (0.5,) * BEHAVIOR_DIM)
    plasticity_spent: float = 0.0
    forage_streak: int = 0
    last_cell: Optional[Tuple[int, int]] = None

    def __post_init__(self) -> None:
        if len(self.behavior) != BEHAVIOR_DIM:
            raise ValueError("behavior vector must have six entries")

    @property
    def body_size(self) -> float:
        return self.genome.size

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.creature_id, "genome": self.genome.to_dict(), "x": self.x, "y": self.y,
            "heading": self.heading, "energy": self.energy, "currency": self.currency,
            "age": self.age, "alive": self.alive, "behavior": list(self.behavior),
            "plasticity_spent": self.plasticity_spent, "forage_streak": self.forage_streak,
        }


class Terrain:
    """Procedural 2D resource terrain with obstacles and exploration tracking."""

    def __init__(self, size: int, rng: PCG64, obstacle_rate: float = 0.08):
        if not isinstance(size, int) or isinstance(size, bool) or size < 4:
            raise ValueError("terrain size must be an integer >= 4")
        if not (0.0 <= obstacle_rate < 0.5):
            raise ValueError("obstacle_rate must be in [0, 0.5)")
        self.size = size
        self.resources: List[float] = [0.0] * (size * size)
        self.obstacles = set()
        for y in range(size):
            for x in range(size):
                idx = y * size + x
                if rng.next_f64() < obstacle_rate and (x, y) != (0, 0):
                    self.obstacles.add((x, y))
                else:
                    self.resources[idx] = 0.2 + 1.0 * rng.next_f64()

    def index(self, x: int, y: int) -> int:
        return (y % self.size) * self.size + (x % self.size)

    def passable(self, x: int, y: int) -> bool:
        return (x % self.size, y % self.size) not in self.obstacles

    def resource_at(self, x: int, y: int) -> float:
        return self.resources[self.index(x, y)]

    def consume(self, x: int, y: int, amount: float) -> float:
        if amount < 0.0 or not math.isfinite(amount):
            raise ValueError("amount must be finite and >= 0")
        idx = self.index(x, y)
        taken = min(self.resources[idx], amount)
        self.resources[idx] -= taken
        return taken

    def explored_fraction(self, visited: set) -> float:
        total = self.size * self.size
        return len(visited) / float(total) if total else 0.0


@dataclass(frozen=True)
class MarketItem:
    """A creature-sim market item: force term, overlap rule, and genome edit."""

    name: str
    cost: float
    gene_index: int
    delta: float
    force_term: str
    track: str
    overlap: str = "additive"
    force_vector: Tuple[float, float, float] = (0.0, 0.0, 0.0)

    def wire_format(self) -> Dict[str, Any]:
        """E4: canonical item wire format (force term + overlap rule + genome edit)."""
        return {
            "v": "fluidfly-item-v1",
            "id": self.name,
            "force": {"term": self.force_term, "vector": list(self.force_vector)},
            "overlap": self.overlap,
            "genome": {str(self.gene_index): self.delta},
            "cost": self.cost,
            "track": self.track,
        }


class Market:
    """Upgrade market. Each item edits one gene and is a force term with overlap rule."""

    ITEMS: Tuple[MarketItem, ...] = (
        MarketItem("flagella", 1.0, 1, 0.15, "thrust", "speed", "additive", (0.010, 0.0, 0.0)),
        MarketItem("digestive_gland", 1.5, 3, 0.15, "energy_gain", "foraging", "additive", (0.0, 0.005, 0.0)),
        MarketItem("metabolic_core", 1.2, 2, -0.10, "metabolic_drag", "metabolism", "replace", (0.0, 0.0, -0.002)),
        MarketItem("sensor_crown", 1.3, 4, 0.20, "sense_radius", "cognition", "max", (0.003, 0.0, 0.0)),
        MarketItem("armor_plates", 1.8, 0, 0.15, "body_mass", "armor", "additive", (0.0, -0.003, 0.0)),
        MarketItem("plastic_brain", 2.0, 5, 0.20, "plasticity_rate", "cognition", "replace", (0.0, 0.0, 0.003)),
    )

    def __init__(self) -> None:
        self.trades = 0
        self.spent = 0.0

    def item(self, name: str) -> MarketItem:
        for item in self.ITEMS:
            if item.name == name:
                return item
        raise KeyError(f"unknown market item {name!r}")

    def buy(self, creature: Creature, name: str) -> bool:
        item = self.item(name)
        if not creature.alive or creature.currency < item.cost:
            return False
        creature.currency -= item.cost
        genes = list(creature.genome.genes)
        genes[item.gene_index] = min(1.0, max(0.0, genes[item.gene_index] + item.delta))
        # E9: the purchase edits the genome; there is no inventory count.
        creature.genome = Genome(tuple(genes))
        self.trades += 1
        self.spent += item.cost
        return True

    @staticmethod
    def apply_item_force(active: Dict[str, Tuple[float, float, float]], name: str) -> Dict[str, Tuple[float, float, float]]:
        item = next(it for it in Market.ITEMS if it.name == name)
        return apply_overlap(active, item.name, item.force_vector, item.overlap)

    def buy_best_affordable(self, creature: Creature) -> Optional[str]:
        affordable = [item for item in self.ITEMS if creature.currency >= item.cost]
        if not affordable:
            return None
        # Deterministic: cheapest first, then catalog order.
        item = min(affordable, key=lambda it: (it.cost, it.name))
        return item.name if self.buy(creature, item.name) else None


def apply_plasticity(creature: Creature, target_behavior: Sequence[float], *, rate: float,
                     cost_coeff: float) -> float:
    """Drift expression toward target behavior; cost scales with total delta.

    Returns the energy cost charged (0 if energy is insufficient or delta is 0).
    """
    if len(target_behavior) != BEHAVIOR_DIM:
        raise ValueError("target_behavior must have six entries")
    if rate < 0.0 or cost_coeff < 0.0:
        raise ValueError("rate and cost_coeff must be >= 0")
    deltas = []
    for cur, target in zip(creature.behavior, target_behavior):
        d = float(target) - cur
        if d > rate:
            d = rate
        elif d < -rate:
            d = -rate
        deltas.append(d)
    cost = cost_coeff * math.fsum(abs(d) for d in deltas)
    if cost <= 0.0:
        return 0.0
    if creature.energy <= cost:
        return 0.0
    creature.energy -= cost
    creature.behavior = tuple(c + d for c, d in zip(creature.behavior, deltas))
    creature.plasticity_spent += cost
    return cost


class Player:
    """Scripted player whose behavior is the plasticity target for nearby creatures."""

    def __init__(self, size: int, behavior: Sequence[float] = (0.8, 0.2, 0.7, 0.3, 0.6, 0.4)):
        if len(behavior) != BEHAVIOR_DIM:
            raise ValueError("behavior must have six entries")
        self.x = 0
        self.y = 0
        self.size = size
        self.behavior = tuple(float(v) for v in behavior)
        self.path: List[Tuple[int, int]] = []

    def step(self, terrain: Terrain) -> None:
        best = None
        for dx, dy in DIRS:
            nx, ny = (self.x + dx) % self.size, (self.y + dy) % self.size
            if not terrain.passable(nx, ny):
                continue
            score = terrain.resource_at(nx, ny)
            if best is None or score > best[0]:
                best = (score, nx, ny)
        if best is not None:
            _, self.x, self.y = best
            self.path.append((self.x, self.y))


class CreatureSim:
    """Headless creature-sim loop built entirely in the adapter layer."""

    def __init__(self, config_path: str | Path = DEFAULT_CONFIG, *, seed: int = 42,
                 terrain_size: int = 16, initial_population: int = 12,
                 carrying_capacity: int = 24, closed_loop: bool = False,
                 influence_radius: int = 3):
        self.config = load_adapter_config(config_path, closed_loop=closed_loop)
        self.engine = Engine(self.config)
        self.seed = int(seed)
        self.rng = derive_stream(self.seed, "game")
        self.terrain = Terrain(terrain_size, self.rng)
        self.market = Market()
        self.player = Player(terrain_size)
        self.carrying_capacity = int(carrying_capacity)
        self.influence_radius = int(influence_radius)
        self.creatures: List[Creature] = []
        self.visited = set()
        self.births = 0
        self.deaths = 0
        self.tick = 0
        self._next_id = 0
        # E8: exploration is driven by the Kenyon-cell novelty signal.
        self.explorer = SparseKC(32, 4, 2, derive_stream(self.seed, "explore"))
        self.explorer.novelty([0.0, 0.0])
        self.novelty_calls = 0
        # E11: refugia preserve dormant genomes when a clade hits zero.
        self.refugia: List[Genome] = []
        self.refugium_capacity = 32
        self.extinct = False
        self.extinction_events = 0
        self.auto_refugia = False
        for _ in range(initial_population):
            self._spawn()

    def _free_cell(self) -> Tuple[int, int]:
        for _ in range(1000):
            x = self.rng.next_bounded(self.terrain.size)
            y = self.rng.next_bounded(self.terrain.size)
            if self.terrain.passable(x, y):
                return x, y
        return 0, 0

    def _spawn(self, parent: Optional[Creature] = None) -> Creature:
        x, y = self._free_cell()
        genome = Genome.random(self.rng) if parent is None else parent.genome.mutate(self.rng)
        creature = Creature(
            creature_id=self._next_id, genome=genome, x=x, y=y,
            heading=self.rng.next_bounded(4), energy=1.0,
            behavior=genome.behavior,
        )
        self._next_id += 1
        self.creatures.append(creature)
        return creature

    def alive(self) -> List[Creature]:
        return [c for c in self.creatures if c.alive]

    def birth_probability(self, n_alive: int) -> float:
        """E6: soft logistic birth probability with a small floor (no hard cap)."""
        k = max(1, int(self.carrying_capacity))
        return 0.5 * max(0.02, 1.0 - n_alive / float(k))

    def _candidate_novelty(self, x: int, y: int) -> float:
        size = float(self.terrain.size)
        code = set(self.explorer.encode([x / size, y / size]))
        ref = set(self.explorer.last_active)
        if not ref:
            return 1.0
        union = len(code | ref)
        return 1.0 - (len(code & ref) / union if union else 1.0)

    def reseed_from_refugia(self, count: int = 1) -> int:
        """E11: explicit clade-at-zero recovery from dormant refugium genomes."""
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            raise ValueError("count must be an integer >= 0")
        restored = 0
        for _ in range(count):
            if not self.refugia:
                break
            genome = self.refugia.pop(0)
            x, y = self._free_cell()
            creature = Creature(creature_id=self._next_id, genome=genome, x=x, y=y,
                                energy=1.0, behavior=genome.behavior)
            self._next_id += 1
            self.creatures.append(creature)
            restored += 1
        if restored and self.alive():
            self.extinct = False
        return restored

    def _field_drift(self, creature: Creature) -> Optional[int]:
        """Dominant field axis as a heading hint (closed-loop runs only)."""
        field = self.engine.field
        nx, ny = field.nx, field.ny
        ix = creature.x % nx
        iy = creature.y % ny
        cell = iy * nx + ix
        ux, uy = field.ux[cell], field.uy[cell]
        if abs(ux) < 1e-6 and abs(uy) < 1e-6:
            return None
        if abs(ux) >= abs(uy):
            return 0 if ux >= 0 else 1
        return 2 if uy >= 0 else 3

    def step(self) -> Dict[str, Any]:
        self.tick += 1
        self.engine.step()
        self.player.step(self.terrain)
        size = self.terrain.size
        for c in self.creatures:
            if not c.alive:
                continue
            c.age += 1
            c.energy -= c.genome.metabolism * (0.5 + 0.5 * c.body_size)
            # E7: every power track pays its named hard counter.
            c.energy -= math.fsum(counter_pressure(c).values())
            if c.energy <= 0.0:
                c.alive = False
                self.deaths += 1
                if len(self.refugia) < self.refugium_capacity:
                    self.refugia.append(c.genome)
                continue
            drift = self._field_drift(c)
            # E8: novelty-driven exploration, no hardcoded waypoints.
            best = None
            for idx, (dx, dy) in enumerate(DIRS):
                nx, ny = (c.x + dx) % size, (c.y + dy) % size
                if not self.terrain.passable(nx, ny):
                    continue
                score = self._candidate_novelty(nx, ny)
                if drift is not None and idx == drift:
                    score += 0.05
                if best is None or score > best[0] + 1e-12:
                    best = (score, idx, nx, ny)
            if best is not None:
                _, c.heading, c.x, c.y = best
            self.novelty_calls += 1
            self.explorer.novelty([c.x / float(size), c.y / float(size)])
            self.visited.add((c.x, c.y))
            # E3: anti-idle-farm rule and named faucet/sink accounting.
            cell = (c.x, c.y)
            c.forage_streak = c.forage_streak + 1 if c.last_cell == cell else 0
            c.last_cell = cell
            factor = anti_idle_factor(c.forage_streak)
            gain = self.terrain.consume(c.x, c.y, 0.30 * c.genome.digestion) * factor
            c.energy += gain
            c.currency += 0.5 * gain  # faucet: forage
            if c.age % 20 == 0:
                self.market.buy_best_affordable(c)  # sink: market_purchase
            dist = abs(c.x - self.player.x) + abs(c.y - self.player.y)
            if dist <= self.influence_radius:
                apply_plasticity(c, self.player.behavior, rate=0.05, cost_coeff=0.5)
            if c.energy > 1.8 and self.rng.next_f64() < self.birth_probability(len(self.alive())):
                c.energy -= 1.0
                child = self._spawn(parent=c)
                child.x, child.y = c.x, c.y
                self.births += 1
        if not self.alive() and not self.extinct:
            self.extinct = True
            self.extinction_events += 1
            if self.auto_refugia and self.refugia:
                self.reseed_from_refugia(min(2, len(self.refugia)))
        return self.metrics()

    def run(self, ticks: int) -> Dict[str, Any]:
        if not isinstance(ticks, int) or isinstance(ticks, bool) or ticks < 0:
            raise ValueError("ticks must be a non-negative integer")
        for _ in range(ticks):
            self.step()
        return self.metrics()

    def metrics(self) -> Dict[str, Any]:
        alive = self.alive()
        n = float(len(alive)) if alive else 1.0
        return {
            "tick": self.tick,
            "population": len(alive),
            "births": self.births,
            "deaths": self.deaths,
            "mean_energy": math.fsum(c.energy for c in alive) / n,
            "mean_currency": math.fsum(c.currency for c in alive) / n,
            "market_trades": self.market.trades,
            "market_spent": self.market.spent,
            "plasticity_spent": math.fsum(c.plasticity_spent for c in self.creatures),
            "explored_fraction": self.terrain.explored_fraction(self.visited),
            "remaining_resource": math.fsum(self.terrain.resources),
            "carrying_capacity": self.carrying_capacity,
            "extinct": self.extinct,
            "refugia": len(self.refugia),
            "extinction_events": self.extinction_events,
            "novelty_calls": self.novelty_calls,
        }


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Parse CLI arguments, run the creature simulation, and print its metrics."""
    parser = argparse.ArgumentParser(prog="fluidfly-game", description="FLUIDFLY creature-sim adapter")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--ticks", type=int, default=200)
    parser.add_argument("--terrain-size", type=int, default=16)
    parser.add_argument("--population", type=int, default=12)
    parser.add_argument("--capacity", type=int, default=24)
    parser.add_argument("--closed-loop", action="store_true")
    args = parser.parse_args(argv)
    sim = CreatureSim(args.config, seed=args.seed, terrain_size=args.terrain_size,
                      initial_population=args.population, carrying_capacity=args.capacity,
                      closed_loop=args.closed_loop)
    metrics = sim.run(args.ticks)
    print("FLUIDFLY creature sim")
    for key, value in metrics.items():
        print(f"  {key}: {value:.4f}" if isinstance(value, float) else f"  {key}: {value}")
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    (artifacts / "game_metrics.json").write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n",
                                                 encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
