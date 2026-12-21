# SPDX-License-Identifier: Apache-2.0
"""Four mandatory controllers and the benchmark table (GATES R1-R4).

Controllers
-----------
1. ``connectome``  : conductance-LIF substrate on the reference graph.
2. ``shuffled``    : same graph after degree-matched wiring shuffle.
3. ``random``      : uniform random directed graph with the same neuron/edge counts.
4. ``mlp``         : plain MLP with exactly the same trainable parameter count as
   the connectome graph's synapse count.

Every benchmark table prints all four columns and marks a row ``LOSS`` when the
connectome controller does not beat at least one baseline. The shuffled-wiring
A/B is exercised in CI by ``tests/test_baselines.py`` and ``tools/gate3_baselines.py``.
"""
from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

from core.math import PCG64

from .graph import CSRGraph, surrogate_graph, uniform_random_graph
from .lif import LIFParams
from .substrate import EonBridgeSubstrate, ShiuSubstrate

__all__ = [
    "ConnectomeController",
    "ShuffledController",
    "RandomController",
    "MLPController",
    "run_benchmark",
    "format_benchmark_table",
    "pearson_correlation",
    "parity_check",
    "CONTROLLER_NAMES",
]

CONTROLLER_NAMES = ("connectome", "shuffled", "random", "mlp")


class _LIFController:
    name = "lif"

    def __init__(self, graph: CSRGraph, params: LIFParams | None = None):
        self.substrate = ShiuSubstrate(graph, params=params)
        self.n = graph.n_neurons
        self.total_spikes = 0

    def reset(self) -> None:
        self.substrate.reset()
        self.total_spikes = 0

    def step(self, drive: Sequence[float]) -> List[int]:
        spikes = self.substrate.step(drive)
        self.total_spikes += len(spikes)
        return spikes

    def spike_counts(self) -> List[int]:
        return self.substrate.spike_counts()

    @property
    def param_count(self) -> int:
        return self.substrate.graph.nnz


class ConnectomeController(_LIFController):
    """Conductance-LIF controller on the reference connectome graph."""

    name = "connectome"


class ShuffledController(_LIFController):
    """Conductance-LIF controller on a degree-matched shuffled copy of the graph."""

    name = "shuffled"

    def __init__(self, graph: CSRGraph, rng: PCG64, params: LIFParams | None = None):
        super().__init__(graph.shuffled_wiring(rng), params=params)


class RandomController(_LIFController):
    """Conductance-LIF controller on a uniform random graph of equal size."""

    name = "random"

    def __init__(self, n_neurons: int, nnz: int, rng: PCG64, params: LIFParams | None = None):
        super().__init__(uniform_random_graph(n_neurons, nnz, rng), params=params)


class MLPController:
    """Plain MLP baseline with exactly the connectome's synapse parameter count."""

    name = "mlp"

    def __init__(self, n_neurons: int, param_count: int, rng: PCG64):
        if not isinstance(n_neurons, int) or isinstance(n_neurons, bool) or n_neurons < 2:
            raise ValueError("n_neurons must be an integer >= 2")
        if not isinstance(param_count, int) or isinstance(param_count, bool) or param_count < 0:
            raise ValueError("param_count must be an integer >= 0")
        self.n = n_neurons
        self.target_params = param_count
        # Choose hidden width so the dense MLP fits, then pad to exact count.
        hidden = 1
        while 2 * n_neurons * (hidden + 1) + hidden + n_neurons <= param_count:
            hidden += 1
        self.hidden = hidden
        self.W1 = [[rng.next_gauss() / math.sqrt(n_neurons) for _ in range(n_neurons)]
                   for _ in range(hidden)]
        self.b1 = [rng.next_gauss() * 0.1 for _ in range(hidden)]
        self.W2 = [[rng.next_gauss() / math.sqrt(hidden) for _ in range(hidden)]
                   for _ in range(n_neurons)]
        self.b2 = [rng.next_gauss() * 0.1 for _ in range(n_neurons)]
        used = len(self.W1) * n_neurons + len(self.b1) + len(self.W2) * hidden + len(self.b2)
        if used > param_count:
            raise ValueError("param_count too small for MLP baseline")
        self.extra = [rng.next_gauss() * 0.01 for _ in range(param_count - used)]
        self.spike_counts_vec = [0] * n_neurons
        self.total_spikes = 0
        self.last_out = [0.0] * n_neurons

    @property
    def param_count(self) -> int:
        """Number of trainable parameters (equals the connectome synapse count)."""
        used = len(self.W1) * self.n + len(self.b1) + len(self.W2) * self.hidden + len(self.b2)
        return used + len(self.extra)

    def reset(self) -> None:
        """Reset spike counters and last output."""
        self.spike_counts_vec = [0] * self.n
        self.total_spikes = 0
        self.last_out = [0.0] * self.n

    def step(self, drive: Sequence[float]) -> List[int]:
        """Run one forward pass; returns the indices of the top-10% spiking units."""
        if len(drive) != self.n:
            raise ValueError("drive length mismatch")
        # Rational activation avoids libm transcendentals.
        h = []
        for r in range(self.hidden):
            z = self.b1[r]
            row = self.W1[r]
            for i in range(self.n):
                z += row[i] * float(drive[i])
            h.append(z / (1.0 + abs(z)))
        out = []
        for j in range(self.n):
            z = self.b2[j]
            row = self.W2[j]
            for r in range(self.hidden):
                z += row[r] * h[r]
            if self.extra:
                z += self.extra[j % len(self.extra)] * 0.01
            out.append(z)
        self.last_out = out
        # Top 10% activations spike; deterministic tie-break by index.
        k = max(1, self.n // 10)
        ranked = sorted(range(self.n), key=lambda j: (-out[j], j))[:k]
        spikes = sorted(ranked)
        for j in spikes:
            self.spike_counts_vec[j] += 1
        self.total_spikes += len(spikes)
        return spikes

    def spike_counts(self) -> List[int]:
        """Return per-neuron spike counts since the last reset."""
        return list(self.spike_counts_vec)


def _stimulus(n: int, stimulated: Sequence[int]) -> List[float]:
    drive = [0.0] * n
    for i in stimulated:
        drive[i] = 900.0  # mV/s, enough to evoke spikes in LIF populations
    return drive


def run_benchmark(n_neurons: int = 48, mean_degree: float = 6.0, steps: int = 40,
                  seed: int = 123, stim_count: int = 6, target_count: int = 10) -> Dict[str, object]:
    """Run all four controllers on one fixed propagation task and score them.

    Task: stimulate a fixed subset of neurons for ``steps`` brain steps; score is
    the fraction of all spikes that land on the target group (neurons with the
    strongest direct synaptic input from the stimulated group in the reference
    graph). Score is in [0, 1]. A ``LOSS`` flag is set if the connectome does not
    beat every baseline.
    """
    if n_neurons < 8 or steps < 1:
        raise ValueError("benchmark needs n_neurons >= 8 and steps >= 1")
    rng = PCG64(seed, 54)
    base_graph = surrogate_graph(n_neurons, mean_degree, rng)
    stimulated = list(range(stim_count))
    incoming_weight = [0.0] * n_neurons
    for post in range(n_neurons):
        for k in range(base_graph.indptr[post], base_graph.indptr[post + 1]):
            if base_graph.indices[k] in stimulated:
                incoming_weight[post] += base_graph.weights[k]
    target = sorted(range(n_neurons), key=lambda j: (-incoming_weight[j], j))[:target_count]
    target_set = set(target)
    drive = _stimulus(n_neurons, stimulated)

    controllers = {
        "connectome": ConnectomeController(base_graph),
        "shuffled": ShuffledController(base_graph, PCG64(seed, 54)),
        "random": RandomController(n_neurons, base_graph.nnz, PCG64(seed, 54)),
        "mlp": MLPController(n_neurons, base_graph.nnz, PCG64(seed, 54)),
    }
    results: Dict[str, Dict[str, float]] = {}
    for name in CONTROLLER_NAMES:
        ctrl = controllers[name]
        ctrl.reset()
        for _ in range(steps):
            ctrl.step(drive)
        counts = ctrl.spike_counts()
        total = sum(counts)
        hits = sum(counts[j] for j in target_set)
        score = hits / total if total > 0 else 0.0
        results[name] = {
            "score": round(score, 4),
            "spikes": int(total),
            "param_count": int(ctrl.param_count),
        }
    best_baseline = max(results[n]["score"] for n in ("shuffled", "random", "mlp"))
    connectome_loss = results["connectome"]["score"] < best_baseline
    return {
        "seed": seed,
        "n_neurons": n_neurons,
        "nnz": base_graph.nnz,
        "steps": steps,
        "targets": target,
        "results": results,
        "connectome_loss": connectome_loss,
    }


def format_benchmark_table(report: Dict[str, object]) -> str:
    """Render the four mandatory columns; mark rows where connectome loses."""
    results = report["results"]  # type: ignore[index]
    header = f"{'controller':<12} {'score':>8} {'spikes':>8} {'params':>8}"
    lines = [f"benchmark seed={report['seed']} n={report['n_neurons']} nnz={report['nnz']} steps={report['steps']}",
             header, "-" * len(header)]
    for name in CONTROLLER_NAMES:
        r = results[name]  # type: ignore[index]
        mark = "  <-- LOSS" if (name == "connectome" and report.get("connectome_loss")) else ""
        lines.append(f"{name:<12} {r['score']:>8.4f} {r['spikes']:>8d} {r['param_count']:>8d}{mark}")
    return "\n".join(lines)


def pearson_correlation(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Pearson correlation coefficient; returns 0.0 for degenerate input."""
    n = min(len(xs), len(ys))
    if n < 2:
        return 0.0
    mx = sum(xs[:n]) / n
    my = sum(ys[:n]) / n
    num = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    dx = sum((xs[i] - mx) ** 2 for i in range(n))
    dy = sum((ys[i] - my) ** 2 for i in range(n))
    if dx <= 0.0 or dy <= 0.0:
        return 0.0
    return num / math.sqrt(dx * dy)


def parity_check(graph: CSRGraph, steps: int = 30, seed: int = 7) -> Dict[str, float]:
    """R5: eon-bridge vs shiu firing-rate correlation on identical input."""
    rng = PCG64(seed, 54)
    n = graph.n_neurons
    drive = [0.0] * n
    for i in range(0, n, max(1, n // 8)):
        drive[i] = 900.0
    shiu = ShiuSubstrate(graph)
    eon = EonBridgeSubstrate(graph)
    for _ in range(steps):
        shiu.step(drive)
        eon.step(drive)
    corr = pearson_correlation(shiu.rates_hz(), eon.rates_hz())
    return {"correlation": corr, "shiu_spikes": shiu.total_spikes, "eon_spikes": eon.total_spikes}
