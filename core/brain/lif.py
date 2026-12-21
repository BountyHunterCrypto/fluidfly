# SPDX-License-Identifier: Apache-2.0
"""Leaky integrate-and-fire population dynamics on a CSR graph.

Original implementation written from the published LIF equations; no external
code is copied. Two deterministic integration modes are provided:

``conductance`` (Shiu-style alpha conductance)::

    g_j <- g_j - dt/tau_syn * g_j
    v_j <- v_j + dt/tau_m * (v_rest - v_j + g_j)

``current`` (Eon-bridge-style current injection)::

    g_j <- g_j - dt/tau_syn * g_j
    v_j <- v_j + dt/tau_m * (v_rest - v_j) + g_j

In both modes a spike fires when ``v_j >= v_threshold`` outside refractory
time, resets ``v_j`` and ``g_j``, and delivers ``w_ij * synaptic_gain_mv`` to
postsynaptic conductances on the next step. All math is explicit arithmetic
(no libm transcendentals), so results are platform-stable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from .graph import CSRGraph

__all__ = ["LIFParams", "LIFNetwork"]


@dataclass(frozen=True)
class LIFParams:
    """LIF constants in SI/millivolt units (defaults follow Shiu et al. 2023)."""

    dt_s: float = 1.0 / 240.0
    tau_m_s: float = 0.020
    tau_syn_s: float = 0.005
    v_rest_mv: float = -52.0
    v_reset_mv: float = -52.0
    v_threshold_mv: float = -45.0
    refractory_s: float = 0.0022
    synaptic_gain_mv: float = 8.0
    drive_gain_mv: float = 1.0
    mode: str = "conductance"

    def validate(self) -> None:
        """Validate LIF constants; raises ``ValueError`` on invalid values."""
        for name in ("dt_s", "tau_m_s", "tau_syn_s"):
            v = getattr(self, name)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(float(v)) or v <= 0.0:
                raise ValueError(f"{name} must be finite and > 0")
        if self.v_threshold_mv <= self.v_rest_mv:
            raise ValueError("v_threshold_mv must exceed v_rest_mv")
        if self.refractory_s < 0.0:
            raise ValueError("refractory_s must be >= 0")
        if self.mode not in ("conductance", "current"):
            raise ValueError("mode must be 'conductance' or 'current'")


class LIFNetwork:
    """Deterministic LIF population with spike-driven sparse propagation."""

    def __init__(self, graph: CSRGraph, params: Optional[LIFParams] = None):
        if not isinstance(graph, CSRGraph):
            raise TypeError("graph must be a CSRGraph")
        self.graph = graph
        self.params = params or LIFParams()
        self.params.validate()
        self.n = graph.n_neurons
        self.v = [self.params.v_rest_mv] * self.n
        self.g = [0.0] * self.n
        self.refractory_until = [0.0] * self.n
        self.spike_counts = [0] * self.n
        self.total_spikes = 0
        self.time_s = 0.0
        self.last_spikes: List[int] = []
        self._build_outgoing()

    def _build_outgoing(self) -> None:
        n = self.n
        g = self.graph
        counts = [0] * n
        for pre in g.indices:
            counts[pre] += 1
        out_ptr = [0] * (n + 1)
        running = 0
        for i, c in enumerate(counts):
            out_ptr[i] = running
            running += c
        out_ptr[n] = running
        fill = out_ptr[:-1][:]
        out_idx = [0] * g.nnz
        out_w = [0.0] * g.nnz
        for post in range(n):
            for k in range(g.indptr[post], g.indptr[post + 1]):
                pre = g.indices[k]
                pos = fill[pre]
                out_idx[pos] = post
                out_w[pos] = g.weights[k]
                fill[pre] += 1
        self._out_ptr = out_ptr
        self._out_idx = out_idx
        self._out_w = out_w

    def reset(self) -> None:
        """Reset membrane, conductance, refractory, spike, and clock state."""
        self.v = [self.params.v_rest_mv] * self.n
        self.g = [0.0] * self.n
        self.refractory_until = [0.0] * self.n
        self.spike_counts = [0] * self.n
        self.total_spikes = 0
        self.time_s = 0.0
        self.last_spikes = []

    def step(self, external_drive_mv_per_s: Optional[Sequence[float]] = None,
             dt_s: Optional[float] = None) -> List[int]:
        """Advance one brain step; returns the list of spiking neuron indices."""
        p = self.params
        dt = p.dt_s if dt_s is None else float(dt_s)
        if not math.isfinite(dt) or dt <= 0.0:
            raise ValueError("dt_s must be finite and > 0")
        drive = external_drive_mv_per_s
        if drive is not None and len(drive) != self.n:
            raise ValueError("external drive length does not match neuron count")
        self.time_s += dt
        decay = dt / p.tau_syn_s
        if decay > 1.0:
            raise ValueError("dt_s exceeds synaptic time constant stability limit")
        m_scale = dt / p.tau_m_s
        v_rest = p.v_rest_mv
        v_reset = p.v_reset_mv
        v_th = p.v_threshold_mv
        t = self.time_s
        v, g, refr = self.v, self.g, self.refractory_until
        spikes: List[int] = []
        for j in range(self.n):
            if t < refr[j]:
                v[j] = v_reset
                g[j] = 0.0
                continue
            gj = g[j] - decay * g[j]
            g[j] = gj
            vj = v[j]
            if p.mode == "conductance":
                vj += m_scale * (v_rest - vj + gj)
            else:
                vj += m_scale * (v_rest - vj) + gj
            if drive is not None:
                vj += drive[j] * dt * p.drive_gain_mv
            if vj >= v_th:
                spikes.append(j)
                v[j] = v_reset
                g[j] = 0.0
                refr[j] = t + p.refractory_s
                self.spike_counts[j] += 1
            else:
                v[j] = vj
        # Propagate this step's spikes to postsynaptic conductances for next step.
        gain = p.synaptic_gain_mv
        out_ptr, out_idx, out_w = self._out_ptr, self._out_idx, self._out_w
        for pre in spikes:
            for k in range(out_ptr[pre], out_ptr[pre + 1]):
                g[out_idx[k]] += out_w[k] * gain
        self.total_spikes += len(spikes)
        self.last_spikes = spikes
        return spikes

    def rates_hz(self) -> List[float]:
        """Mean firing rate per neuron since reset (Hz)."""
        if self.time_s <= 0.0:
            return [0.0] * self.n
        return [c / self.time_s for c in self.spike_counts]

    def state_dict(self) -> Dict[str, object]:
        """JSON-safe state for determinism hashing/snapshots."""
        return {
            "time_s": self.time_s,
            "v": list(self.v),
            "g": list(self.g),
            "refractory_until": list(self.refractory_until),
            "spike_counts": list(self.spike_counts),
            "total_spikes": self.total_spikes,
            "last_spikes": list(self.last_spikes),
        }

    def restore(self, state: Dict[str, object]) -> None:
        """Restore from :meth:`state_dict` output."""
        self.time_s = float(state["time_s"])
        self.v = [float(x) for x in state["v"]]
        self.g = [float(x) for x in state["g"]]
        self.refractory_until = [float(x) for x in state["refractory_until"]]
        self.spike_counts = [int(x) for x in state["spike_counts"]]
        self.total_spikes = int(state["total_spikes"])
        self.last_spikes = [int(x) for x in state["last_spikes"]]
