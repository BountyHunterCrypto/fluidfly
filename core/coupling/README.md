# core.coupling

Gate 3 coupling layer. Two swappable bridge implementations and the body-force
assembler connect the brain layer to the LBM field without encoding biological
claims beyond the documented mapping.

## Bridge mappings (X1, X2, X3)

Selected by `coupling.bridge` (`linear` or `saturating`), parameterized by
`coupling.sensory_gain`, `coupling.readout_gain`:

| Mapping | linear | saturating |
| --- | --- | --- |
| sensory state `s` -> features `y` | `sensory_gain*s + bias` | `sensory_gain*s/(1+|s|) + bias` |
| descending readout `r` -> force command `a` | `readout_gain*r` | `readout_gain*r/(1+|r|)` |

The brain controller maps features to per-neuron drive through a deterministic
sparse sensor-to-neuron weight matrix (first <= 64 neurons, scaled by
`brain.drive_gain * coupling.sensory_gain`, default 2000 mV/s per weighted feature).

## Body-force assembly

`ForceAssembler` computes, per lattice cell::

    f = alpha * force_scale * a_desc - beta * grad(p) + gamma * (omega x u)

with `p` the Jacobi pressure potential (central differences), `omega` physical
vorticity converted to lattice units by `dt_s`, and each component clamped to
`[-max_force, max_force]`. Clamps are counted (`last_clamped`) and logged by the
engine as `force_clamped`; never silent.

Must never: encode unverified biological claims, use wall-clock time, or import
display/ports/adapters/plugins.
