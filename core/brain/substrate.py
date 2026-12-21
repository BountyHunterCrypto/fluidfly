# SPDX-License-Identifier: Apache-2.0
"""NeuralSubstrate contract, brain clock, and four conforming backends.

Backends
--------
- ``surrogate``  : synthetic degree-matched graph, no downloads (default in tests).
- ``shiu``       : conductance-LIF reference on a CSR graph (Shiu et al. 2023 equations).
- ``full-cns``   : subsampled CNS graph with 15 ms decimation (10-20k neurons in deployment).
- ``eon-bridge`` : clean-room current-LIF bridge model on the same CSR graph; the
  external GPL Eon runner is never linked into core and can be attached behind
  an adapter/process boundary later.

All backends implement the same ``NeuralSubstrate`` interface and the same
deterministic brain-clock contract. See the caveat list in each backend README.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Sequence

from core.math import PCG64

from .graph import CSRGraph, surrogate_graph
from .lif import LIFNetwork, LIFParams

__all__ = [
    "NeuralSubstrate",
    "BrainClock",
    "SurrogateSubstrate",
    "ShiuSubstrate",
    "FullCNSSubstrate",
    "EonBridgeSubstrate",
    "make_substrate",
    "BACKENDS",
]

BACKENDS = ("surrogate", "shiu", "full-cns", "eon-bridge")


class BrainClock:
    """Fixed-rate brain clock decoupled from the simulation tick.

    ``advance(sim_dt_s)`` accumulates elapsed simulation time and returns how
    many brain steps of ``1/clock_hz`` seconds are due. This is the only place
    the sim tick and brain cadence meet; jitter in tick size cannot change the
    long-run brain rate.
    """

    def __init__(self, clock_hz: float, sim_dt_s: float):
        if not isinstance(clock_hz, (int, float)) or isinstance(clock_hz, bool) \
                or not (clock_hz > 0.0):
            raise ValueError("clock_hz must be > 0")
        if not isinstance(sim_dt_s, (int, float)) or isinstance(sim_dt_s, bool) \
                or not (sim_dt_s > 0.0):
            raise ValueError("sim_dt_s must be > 0")
        self.clock_hz = float(clock_hz)
        self.brain_dt_s = 1.0 / self.clock_hz
        self.accumulator_s = 0.0
        self.steps_total = 0

    def advance(self, sim_dt_s: float) -> int:
        """Accumulate ``sim_dt_s`` and return due brain steps (>= 0)."""
        if not isinstance(sim_dt_s, (int, float)) or isinstance(sim_dt_s, bool) \
                or not (sim_dt_s > 0.0):
            raise ValueError("sim_dt_s must be > 0")
        self.accumulator_s += float(sim_dt_s)
        due = 0
        # Small epsilon absorbs binary rounding at exact boundaries.
        eps = 1e-12 * self.brain_dt_s
        while self.accumulator_s + eps >= self.brain_dt_s:
            self.accumulator_s -= self.brain_dt_s
            due += 1
        self.steps_total += due
        return due

    def state_dict(self) -> Dict[str, float]:
        """Return JSON-serializable clock accumulator state."""
        return {"accumulator_s": self.accumulator_s, "steps_total": self.steps_total}

    def restore(self, state: Dict[str, float]) -> None:
        """Restore clock state produced by :meth:`state_dict`."""
        self.accumulator_s = float(state["accumulator_s"])
        self.steps_total = int(state["steps_total"])


class NeuralSubstrate(ABC):
    """Common contract for every neural backend (Gate 3, B1)."""

    name: str = "abstract"
    caveat_required: bool = True

    def __init__(self, graph: CSRGraph, params: Optional[LIFParams] = None):
        self.graph = graph
        self.network = LIFNetwork(graph, params)
        self.network_updates = 0

    @property
    def n_neurons(self) -> int:
        """Number of neurons in the substrate's graph."""
        return self.graph.n_neurons

    @property
    def total_spikes(self) -> int:
        """Total spikes emitted since the last reset."""
        return self.network.total_spikes

    @property
    def time_s(self) -> float:
        """Simulated brain time in seconds since the last reset."""
        return self.network.time_s

    def reset(self) -> None:
        """Reset network state and update counters."""
        self.network.reset()
        self.network_updates = 0

    @abstractmethod
    def step(self, external_drive_mv_per_s: Optional[Sequence[float]] = None) -> List[int]:
        """Advance one brain-clock step (or one decimated update) and return spikes."""
        raise NotImplementedError

    def rates_hz(self) -> List[float]:
        """Return per-neuron mean firing rates in Hz since the last reset."""
        return self.network.rates_hz()

    def spike_counts(self) -> List[int]:
        """Return a copy of per-neuron spike counts."""
        return list(self.network.spike_counts)

    def state_dict(self) -> Dict[str, object]:
        """Return JSON-serializable substrate state (backend, network, graph hash)."""
        return {
            "backend": self.name,
            "network": self.network.state_dict(),
            "network_updates": self.network_updates,
            "graph_hash": self.graph.state_hash(),
        }

    def restore(self, state: Dict[str, object]) -> None:
        """Restore substrate state; raises on backend mismatch."""
        if state.get("backend") != self.name:
            raise ValueError("substrate backend mismatch during restore")
        self.network.restore(state["network"])  # type: ignore[arg-type]
        self.network_updates = int(state.get("network_updates", 0))


class SurrogateSubstrate(NeuralSubstrate):
    """Synthetic degree-matched surrogate connectome (zero downloads)."""

    name = "surrogate"

    def __init__(self, n_neurons: int, rng: PCG64, mean_degree: float = 6.0,
                 params: Optional[LIFParams] = None, graph: Optional[CSRGraph] = None):
        if graph is None:
            graph = surrogate_graph(n_neurons, mean_degree, rng)
        super().__init__(graph, params or LIFParams(mode="conductance"))

    def step(self, external_drive_mv_per_s: Optional[Sequence[float]] = None) -> List[int]:
        """Advance one surrogate LIF step and return spiking neuron indices."""
        spikes = self.network.step(external_drive_mv_per_s)
        self.network_updates += 1
        return spikes


class ShiuSubstrate(NeuralSubstrate):
    """Conductance-LIF reference backend using Shiu et al. (2023) constants."""

    name = "shiu"

    def __init__(self, graph: CSRGraph, params: Optional[LIFParams] = None,
                 normalize_fan_in: bool = True, target_fan_in_sum: float = 1.0):
        if normalize_fan_in:
            graph = graph.normalize_fan_in(target_fan_in_sum)
        super().__init__(graph, params or LIFParams(mode="conductance"))

    def step(self, external_drive_mv_per_s: Optional[Sequence[float]] = None) -> List[int]:
        """Advance one conductance-LIF step and return spiking neuron indices."""
        spikes = self.network.step(external_drive_mv_per_s)
        self.network_updates += 1
        return spikes


class FullCNSSubstrate(NeuralSubstrate):
    """Subsampled CNS backend with configurable decimation (default 15 ms)."""

    name = "full-cns"

    def __init__(self, graph: CSRGraph, decimation_ms: float = 15.0,
                 clock_hz: float = 240.0, params: Optional[LIFParams] = None,
                 normalize_fan_in: bool = True, target_fan_in_sum: float = 1.0):
        if not isinstance(decimation_ms, (int, float)) or isinstance(decimation_ms, bool) \
                or not (decimation_ms > 0.0):
            raise ValueError("decimation_ms must be > 0")
        if not isinstance(clock_hz, (int, float)) or isinstance(clock_hz, bool) or not (clock_hz > 0.0):
            raise ValueError("clock_hz must be > 0")
        if normalize_fan_in:
            graph = graph.normalize_fan_in(target_fan_in_sum)
        super().__init__(graph, params or LIFParams(dt_s=1.0 / float(clock_hz), mode="conductance"))
        self.clock_hz = float(clock_hz)
        self.decimation_ms = float(decimation_ms)
        self.decimation_s = self.decimation_ms / 1000.0
        self._accumulator_s = 0.0
        self.decimation_updates = 0

    def step(self, external_drive_mv_per_s: Optional[Sequence[float]] = None) -> List[int]:
        """Advance the decimation clock; updates the LIF network once per window."""
        self._accumulator_s += self.network.params.dt_s
        if self._accumulator_s + 1e-12 < self.decimation_s:
            return []
        self._accumulator_s -= self.decimation_s
        # Integrate the decimated window in stable sub-steps of the brain dt.
        substeps = max(1, int(round(self.decimation_s / self.network.params.dt_s)))
        sub_dt = self.decimation_s / substeps
        spikes: List[int] = []
        for _ in range(substeps):
            spikes.extend(self.network.step(external_drive_mv_per_s, dt_s=sub_dt))
        self.network_updates += 1
        self.decimation_updates += 1
        return spikes

    def reset(self) -> None:
        """Reset network state and the decimation accumulator."""
        super().reset()
        self._accumulator_s = 0.0
        self.decimation_updates = 0

    def state_dict(self) -> Dict[str, object]:
        """Return substrate state including decimation accumulator fields."""
        state = super().state_dict()
        state["decimation_accumulator_s"] = self._accumulator_s
        state["decimation_updates"] = self.decimation_updates
        return state

    def restore(self, state: Dict[str, object]) -> None:
        """Restore substrate and decimation state."""
        super().restore(state)
        self._accumulator_s = float(state.get("decimation_accumulator_s", 0.0))
        self.decimation_updates = int(state.get("decimation_updates", 0))


class EonBridgeSubstrate(NeuralSubstrate):
    """Clean-room current-LIF bridge backend on a CSR graph.

    This is an original implementation of the published LIF bridge equations,
    not a copy of or link to the GPL Eon repository. External Eon execution is
    kept behind an adapter/process boundary; parity is measured against
    :class:`ShiuSubstrate` on identical input.
    """

    name = "eon-bridge"

    def __init__(self, graph: CSRGraph, params: Optional[LIFParams] = None,
                 normalize_fan_in: bool = True, target_fan_in_sum: float = 1.0):
        if normalize_fan_in:
            graph = graph.normalize_fan_in(target_fan_in_sum)
        super().__init__(graph, params or LIFParams(mode="current"))

    def step(self, external_drive_mv_per_s: Optional[Sequence[float]] = None) -> List[int]:
        """Advance one current-LIF bridge step and return spiking neuron indices."""
        spikes = self.network.step(external_drive_mv_per_s)
        self.network_updates += 1
        return spikes


def make_substrate(backend: str, n_neurons: int, rng: PCG64, *,
                   graph: Optional[CSRGraph] = None, clock_hz: float = 240.0,
                   decimation_ms: float = 15.0, normalize_fan_in: bool = True,
                   mean_degree: float = 6.0) -> NeuralSubstrate:
    """Factory used by the engine and tests; ``backend`` is config-selected."""
    if backend not in BACKENDS:
        raise ValueError(f"unknown neural backend {backend!r}; expected one of {BACKENDS}")
    if backend == "surrogate":
        return SurrogateSubstrate(n_neurons, rng, mean_degree=mean_degree, graph=graph)
    if graph is None:
        graph = surrogate_graph(n_neurons, mean_degree, rng)
    if backend == "shiu":
        return ShiuSubstrate(graph, normalize_fan_in=normalize_fan_in)
    if backend == "full-cns":
        return FullCNSSubstrate(graph, decimation_ms=decimation_ms, clock_hz=clock_hz,
                                normalize_fan_in=normalize_fan_in)
    return EonBridgeSubstrate(graph, normalize_fan_in=normalize_fan_in)
