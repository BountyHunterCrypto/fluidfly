# adapters/game — creature sim (front-end d)

Built entirely in the adapter layer using only core public APIs; core is not
edited for this front-end.

- **Genomes:** 40 genes in [0, 1] with mutation; traits (`size`, `speed`,
  `metabolism`, `digestion`, `sense`) and a 6-dimensional `behavior` vector are
  derived from expression.
- **Creatures (dinosaurs):** bodies with size, energy, age, currency, heading,
  upgrades, and a visited-cell trail. They move on a procedural resource terrain,
  eat, metabolize, reproduce up to `carrying_capacity`, and die at zero energy.
- **Market:** six upgrades (`flagella`, `digestive_gland`, `metabolic_core`,
  `sensor_crown`, `armor_plates`, `plastic_brain`), each with a cost, a gene
  edit, and a named force term. Trades and spend are tracked.
- **Player influence:** creatures within `influence_radius` of the scripted
  player drift their expression toward the player's behavior. The energy cost is
  proportional to the total delta (`cost_coeff * sum(|delta|)`), not to the
  expression level.
- **Terrain exploration:** resource patches are consumed; visited-cell coverage
  is reported as `explored_fraction`.
- Optional `--closed-loop` runs the Gate 3 engine loop alongside the creature
  sim, and field velocity can bias creature heading.

```bash
python -m adapters.game --config params/fluidfly-1.0.json --seed 42 --ticks 200
```

Must never: modify core, import core private state, or treat the market/genome
as biological claims. The sim is a deterministic procedural toy built on the
engine, not a biological model.
