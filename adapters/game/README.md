# adapters/game - creature sim (front-end d)

Built entirely in the adapter layer using only core public APIs; core is not
edited for this front-end.

- **Genomes:** 40 genes in [0, 1] with mutation; traits (`size`, `speed`,
  `metabolism`, `digestion`, `sense`) and a 6-dimensional `behavior` vector are
  derived from expression. Random genomes round-trip through `to_dict`/`from_dict`.
- **Creatures (tracers with bodies):** size, energy, age, currency, heading,
  forage streak, and a visited-cell trail. They move on a procedural resource
  terrain, eat, metabolize, pay per-track power counters, reproduce with a soft
  logistic carrying-capacity probability (positive floor, no hard cap), and die
  at zero energy. Dead genomes are stored in refugia; a clade at zero is marked
  extinct until explicitly reseeded from refugia.
- **Market:** six force-term items (`flagella`, `digestive_gland`,
  `metabolic_core`, `sensor_crown`, `armor_plates`, `plastic_brain`), each with
  a cost, genome edit, `fluidfly-item-v1` wire format, force vector, and
  additive/max/replace overlap rule. Purchases edit the genome; there is no
  inventory count.
- **Economy:** named faucet `forage`; sinks `market_purchase` and
  `metabolic_upkeep`; anti-idle-farm rule gives diminishing returns for
  repeatedly foraging the same cell (`max(0.1, 1 - 0.15 * streak)`).
- **Power tracks:** five tracks (`speed`, `armor`, `metabolism`, `foraging`,
  `cognition`), each with a named hard counter applied every tick
  (`viscous_drag`, `armor_upkeep`, `thermal_leak`, `satiation`, `neural_upkeep`).
- **Player influence:** creatures within `influence_radius` of the scripted
  player drift their expression toward the player's behavior. The energy cost is
  proportional to the total delta (`cost_coeff * sum(|delta|)`), not to the
  expression level.
- **Exploration:** direction choice is driven by the `SparseKC` novelty signal
  over neighboring cells (no hardcoded waypoints); visited-cell coverage is
  reported as `explored_fraction`.
- Optional `--closed-loop` runs the Gate 3 engine loop alongside the creature
  sim, and field velocity can bias creature heading.

```bash
python -m adapters.game --config params/fluidfly-1.0.json --seed 42 --ticks 200
```

Must never: modify core, import core private state, or treat the market/genome
as biological claims. The sim is a deterministic procedural toy built on the
engine, not a biological model.
