# SPDX-License-Identifier: Apache-2.0
"""Sparse connectome graphs: CSR storage, normalization, baselines, artifact loader.

The compiled artifact format is produced by ``data/compile.py``: little-endian
int32 ``csr_indptr.bin`` / ``csr_indices.bin`` and float32 ``csr_data.bin``,
row = postsynaptic neuron, column = presynaptic neuron. Core reads the same
format with stdlib only (struct/json/pathlib), never importing the data tools.
"""
from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

from core.math import PCG64

__all__ = ["CSRGraph", "surrogate_graph", "load_compiled_artifact"]


class CSRGraph:
    """Directed synaptic graph in compressed-sparse-row (postsynaptic rows)."""

    def __init__(self, n_neurons: int, indptr: Sequence[int], indices: Sequence[int],
                 weights: Sequence[float]):
        if not isinstance(n_neurons, int) or isinstance(n_neurons, bool) or n_neurons < 1:
            raise ValueError("n_neurons must be an integer >= 1")
        if len(indptr) != n_neurons + 1:
            raise ValueError("indptr length must be n_neurons + 1")
        if len(indices) != len(weights):
            raise ValueError("indices and weights length mismatch")
        if int(indptr[0]) != 0 or int(indptr[-1]) != len(indices):
            raise ValueError("indptr must start at 0 and end at nnz")
        prev = 0
        for v in indptr:
            if not isinstance(v, int) or isinstance(v, bool) or v < prev or v > len(indices):
                raise ValueError("indptr must be non-decreasing integers within [0, nnz]")
            prev = v
        idx_list = [int(v) for v in indices]
        w_list = [float(v) for v in weights]
        for v in idx_list:
            if not (0 <= v < n_neurons):
                raise ValueError(f"index {v} outside neuron range")
        for v in w_list:
            if not math.isfinite(v):
                raise ValueError("weights must be finite")
        self.n_neurons = n_neurons
        self.indptr = [int(v) for v in indptr]
        self.indices = idx_list
        self.weights = w_list
        self.nnz = len(idx_list)

    # ---- construction -----------------------------------------------------
    @classmethod
    def from_edges(cls, n_neurons: int, edges: Iterable[Tuple[int, int, float]]) -> "CSRGraph":
        """Build a canonical CSR graph from ``(pre, post, weight)`` edges.

        Duplicate (pre, post) pairs are summed; each postsynaptic row is sorted
        by presynaptic index so the representation is canonical.
        """
        rows: List[dict] = [dict() for _ in range(n_neurons)]
        for pre, post, w in edges:
            if not (0 <= pre < n_neurons and 0 <= post < n_neurons):
                raise ValueError("edge index outside neuron range")
            if not math.isfinite(float(w)):
                raise ValueError("edge weight must be finite")
            bucket = rows[post]
            bucket[pre] = bucket.get(pre, 0.0) + float(w)
        indptr = [0]
        indices: List[int] = []
        weights: List[float] = []
        for bucket in rows:
            for pre in sorted(bucket):
                indices.append(pre)
                weights.append(bucket[pre])
            indptr.append(len(indices))
        return cls(n_neurons, indptr, indices, weights)

    def copy(self) -> "CSRGraph":
        """Return an independent copy of this graph."""
        return CSRGraph(self.n_neurons, self.indptr[:], self.indices[:], self.weights[:])

    # ---- statistics / normalization --------------------------------------
    def fan_in_sums(self) -> List[float]:
        """Sum of |weight| per postsynaptic neuron."""
        sums = []
        for j in range(self.n_neurons):
            start, end = self.indptr[j], self.indptr[j + 1]
            sums.append(sum(abs(w) for w in self.weights[start:end]))
        return sums

    def normalize_fan_in(self, target_sum: float = 1.0) -> "CSRGraph":
        """Return a copy with each nonzero postsynaptic row scaled to ``target_sum``.

        Rows with zero fan-in are left empty. This is the per-neuron fan-in
        normalization exposed as ``brain.fan_in_normalization``.
        """
        if not isinstance(target_sum, (int, float)) or isinstance(target_sum, bool) \
                or not math.isfinite(float(target_sum)) or target_sum <= 0.0:
            raise ValueError("target_sum must be finite and > 0")
        target = float(target_sum)
        weights = [0.0] * self.nnz
        for j in range(self.n_neurons):
            start, end = self.indptr[j], self.indptr[j + 1]
            fan = sum(abs(w) for w in self.weights[start:end])
            if fan > 0.0:
                scale = target / fan
                for k in range(start, end):
                    weights[k] = self.weights[k] * scale
        return CSRGraph(self.n_neurons, self.indptr[:], self.indices[:], weights)

    def degree_sequences(self):
        """Return (in_degree, out_degree) lists."""
        in_deg = [self.indptr[j + 1] - self.indptr[j] for j in range(self.n_neurons)]
        out_deg = [0] * self.n_neurons
        for pre in self.indices:
            out_deg[pre] += 1
        return in_deg, out_deg

    def shuffled_wiring(self, rng: PCG64) -> "CSRGraph":
        """Degree-matched shuffled wiring baseline.

        Preserves every neuron's in-degree and out-degree (and the multiset of
        weights per postsynaptic row) while randomly reassigning presynaptic
        partners using a Fisher-Yates shuffle on the presynaptic stub list.
        """
        in_deg, out_deg = self.degree_sequences()
        pre_stubs: List[int] = []
        for pre, deg in enumerate(out_deg):
            pre_stubs.extend([pre] * deg)
        # Fisher-Yates shuffle with the injected PCG64 stream.
        for i in range(len(pre_stubs) - 1, 0, -1):
            j = rng.next_bounded(i + 1)
            pre_stubs[i], pre_stubs[j] = pre_stubs[j], pre_stubs[i]
        # Assign stubs to postsynaptic rows, keeping each row's weight list.
        rows: List[List[Tuple[int, float]]] = []
        cursor = 0
        for post in range(self.n_neurons):
            start, end = self.indptr[post], self.indptr[post + 1]
            row_weights = self.weights[start:end]
            row = []
            for k, w in enumerate(row_weights):
                row.append((pre_stubs[cursor], w))
                cursor += 1
            row.sort(key=lambda edge: edge[0])
            rows.append(row)
        indptr = [0]
        indices: List[int] = []
        weights: List[float] = []
        for row in rows:
            for pre, w in row:
                indices.append(pre)
                weights.append(w)
            indptr.append(len(indices))
        return CSRGraph(self.n_neurons, indptr, indices, weights)

    # ---- artifact loading -------------------------------------------------
    @classmethod
    def from_compiled_artifact(cls, path) -> "CSRGraph":
        """Load shard 0 from a compiled artifact directory or shard directory."""
        root = Path(path)
        if (root / "shard_00000").is_dir():
            shard = root / "shard_00000"
        elif root.name.startswith("shard_"):
            shard = root
        else:
            raise FileNotFoundError(f"no shard_00000 under {root}")
        meta_path = shard / "meta.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            n_neurons = int(meta["compile_config"]["n_neurons"])
            nnz = int(meta["nnz"])
        else:
            # Fall back to artifact.json one level up.
            art = json.loads((root / "artifact.json").read_text(encoding="utf-8"))
            n_neurons = int(art["shards"][0]["n_neurons"])
            nnz = int(art["shards"][0]["nnz"])
        indptr_blob = (shard / "csr_indptr.bin").read_bytes()
        indices_blob = (shard / "csr_indices.bin").read_bytes()
        data_blob = (shard / "csr_data.bin").read_bytes()
        if len(indptr_blob) != (n_neurons + 1) * 4:
            raise ValueError("csr_indptr.bin size does not match n_neurons")
        if len(indices_blob) != nnz * 4 or len(data_blob) != nnz * 4:
            raise ValueError("csr_indices/csr_data size does not match nnz")
        indptr = list(struct.unpack(f"<{n_neurons + 1}i", indptr_blob))
        indices = list(struct.unpack(f"<{nnz}i", indices_blob))
        weights = list(struct.unpack(f"<{nnz}f", data_blob))
        return cls(n_neurons, indptr, indices, weights)

    def state_hash(self) -> str:
        """SHA-256 over canonical little-endian graph arrays."""
        material = struct.pack(f"<{len(self.indptr)}i", *self.indptr)
        material += struct.pack(f"<{len(self.indices)}i", *self.indices)
        material += struct.pack(f"<{len(self.weights)}d", *self.weights)
        return hashlib.sha256(material).hexdigest()

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return f"CSRGraph(n={self.n_neurons}, nnz={self.nnz})"


def _degree_sequence(n_neurons: int, mean_degree: float, rng: PCG64) -> List[int]:
    """Heavy-tailed non-negative integer degree sequence with requested mean."""
    mean_degree = max(0.0, float(mean_degree))
    deg = []
    for _ in range(n_neurons):
        # Sum of two uniforms gives a triangular, over-dispersed degree factor.
        factor = rng.next_f64() + rng.next_f64()
        deg.append(int(round(mean_degree * factor)))
    return deg


def surrogate_graph(n_neurons: int, mean_degree: float, rng: PCG64,
                    inhibitory_fraction: float = 0.2) -> CSRGraph:
    """Synthetic surrogate connectome with matched in/out degree distribution.

    Degrees are drawn once for both sides from a triangular over-dispersed
    distribution; presynaptic stubs are shuffled to postsynaptic slots. Weights
    are signed (``inhibitory_fraction`` negative) and each postsynaptic row is
    normalized to fan-in sum 1.0. No downloads and no external data are used.
    """
    if not isinstance(n_neurons, int) or isinstance(n_neurons, bool) or n_neurons < 2:
        raise ValueError("n_neurons must be an integer >= 2")
    if mean_degree <= 0.0:
        raise ValueError("mean_degree must be > 0")
    if not (0.0 <= inhibitory_fraction < 1.0):
        raise ValueError("inhibitory_fraction must be in [0, 1)")
    in_deg = _degree_sequence(n_neurons, mean_degree, rng)
    out_deg = _degree_sequence(n_neurons, mean_degree, rng)
    total_in = sum(in_deg)
    total_out = sum(out_deg)
    # Balance stub counts so every stub can be assigned.
    while total_out < total_in:
        out_deg[rng.next_bounded(n_neurons)] += 1
        total_out += 1
    while total_out > total_in:
        i = rng.next_bounded(n_neurons)
        if out_deg[i] > 0:
            out_deg[i] -= 1
            total_out -= 1
    pre_stubs: List[int] = []
    for pre, deg in enumerate(out_deg):
        pre_stubs.extend([pre] * deg)
    for i in range(len(pre_stubs) - 1, 0, -1):
        j = rng.next_bounded(i + 1)
        pre_stubs[i], pre_stubs[j] = pre_stubs[j], pre_stubs[i]
    rows: List[List[Tuple[int, float]]] = []
    cursor = 0
    for post in range(n_neurons):
        row = []
        for _ in range(in_deg[post]):
            pre = pre_stubs[cursor]
            cursor += 1
            sign = -1.0 if rng.next_f64() < inhibitory_fraction else 1.0
            row.append((pre, sign * (0.25 + rng.next_f64())))
        row.sort(key=lambda edge: edge[0])
        rows.append(row)
    indptr = [0]
    indices: List[int] = []
    weights: List[float] = []
    for row in rows:
        for pre, w in row:
            indices.append(pre)
            weights.append(w)
        indptr.append(len(indices))
    graph = CSRGraph(n_neurons, indptr, indices, weights)
    return graph.normalize_fan_in(1.0)


def uniform_random_graph(n_neurons: int, nnz: int, rng: PCG64) -> CSRGraph:
    """Erdos-Renyi-style directed random graph baseline with ``nnz`` edges."""
    if not isinstance(n_neurons, int) or isinstance(n_neurons, bool) or n_neurons < 2:
        raise ValueError("n_neurons must be an integer >= 2")
    if not isinstance(nnz, int) or isinstance(nnz, bool) or nnz < 0:
        raise ValueError("nnz must be an integer >= 0")
    edges = []
    for _ in range(nnz):
        pre = rng.next_bounded(n_neurons)
        post = rng.next_bounded(n_neurons)
        sign = -1.0 if rng.next_f64() < 0.2 else 1.0
        edges.append((pre, post, sign * (0.25 + rng.next_f64())))
    return CSRGraph.from_edges(n_neurons, edges).normalize_fan_in(1.0)


def load_compiled_artifact(path) -> CSRGraph:
    """Convenience wrapper for :meth:`CSRGraph.from_compiled_artifact`."""
    return CSRGraph.from_compiled_artifact(path)
