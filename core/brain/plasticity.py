# SPDX-License-Identifier: Apache-2.0
"""Optional synaptic plasticity module (non-biological, off by default).

A simple deterministic Hebbian/STDP-style update with pre/post traces. This is
explicitly **non-biological** and is disabled unless ``brain.plasticity_enabled``
is true. It exists so the engine can test whether learning rules alter the
substrate; it is not part of the default connectome-constrained model.
"""
from __future__ import annotations

import math
from typing import List, Sequence

from .graph import CSRGraph

__all__ = ["Plasticity"]


class Plasticity:
    """Trace-based Hebbian weight update; marked non-biological."""

    NON_BIOLOGICAL = True

    def __init__(self, graph: CSRGraph, lr: float = 0.01, decay: float = 0.95,
                 max_abs_weight: float = 4.0):
        if not isinstance(graph, CSRGraph):
            raise TypeError("graph must be a CSRGraph")
        if not math.isfinite(lr) or lr < 0.0:
            raise ValueError("lr must be finite and >= 0")
        if not (0.0 <= decay <= 1.0):
            raise ValueError("decay must be in [0, 1]")
        self.graph = graph
        self.lr = float(lr)
        self.decay = float(decay)
        self.max_abs_weight = float(max_abs_weight)
        self.pre_trace = [0.0] * graph.n_neurons
        self.post_trace = [0.0] * graph.n_neurons
        self.updates = 0

    def step(self, pre_spikes: Sequence[int], post_spikes: Sequence[int]) -> int:
        """Apply one trace update; returns number of weights modified."""
        n = self.graph.n_neurons
        pre_set = [False] * n
        post_set = [False] * n
        for i in pre_spikes:
            if 0 <= i < n:
                pre_set[i] = True
        for j in post_spikes:
            if 0 <= j < n:
                post_set[j] = True
        g = self.graph
        changed = 0
        for post in range(n):
            start, end = g.indptr[post], g.indptr[post + 1]
            for k in range(start, end):
                pre = g.indices[k]
                dw = self.lr * (self.pre_trace[pre] * (1.0 if post_set[post] else 0.0)
                                - self.post_trace[post] * (1.0 if pre_set[pre] else 0.0))
                if dw != 0.0:
                    w = g.weights[k] + dw
                    if w > self.max_abs_weight:
                        w = self.max_abs_weight
                    elif w < -self.max_abs_weight:
                        w = -self.max_abs_weight
                    g.weights[k] = w
                    changed += 1
        for i in range(n):
            self.pre_trace[i] = self.decay * self.pre_trace[i] + (1.0 if pre_set[i] else 0.0)
            self.post_trace[i] = self.decay * self.post_trace[i] + (1.0 if post_set[i] else 0.0)
        self.updates += 1
        return changed

    def state_dict(self):
        """Return JSON-serializable plasticity trace state."""
        return {"pre_trace": list(self.pre_trace), "post_trace": list(self.post_trace),
                "updates": self.updates}

    def restore(self, state) -> None:
        """Restore plasticity trace state produced by :meth:`state_dict`."""
        self.pre_trace = [float(x) for x in state["pre_trace"]]
        self.post_trace = [float(x) for x in state["post_trace"]]
        self.updates = int(state["updates"])
