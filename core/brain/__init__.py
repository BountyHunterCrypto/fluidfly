# SPDX-License-Identifier: Apache-2.0
"""Gate 3 brain layer: LIF substrate, connectome backends, sparse KC, heading, TD."""
from .baselines import (
    CONTROLLER_NAMES,
    ConnectomeController,
    MLPController,
    RandomController,
    ShuffledController,
    format_benchmark_table,
    parity_check,
    pearson_correlation,
    run_benchmark,
)
from .circuits import BrainController, CentralComplex, DescendingReadout, SparseKC, TDAgent
from .graph import CSRGraph, load_compiled_artifact, surrogate_graph, uniform_random_graph
from .lif import LIFNetwork, LIFParams
from .plasticity import Plasticity
from .substrate import (
    BACKENDS,
    BrainClock,
    EonBridgeSubstrate,
    FullCNSSubstrate,
    NeuralSubstrate,
    ShiuSubstrate,
    SurrogateSubstrate,
    make_substrate,
)

__all__ = [
    "BACKENDS",
    "BrainClock",
    "BrainController",
    "CONTROLLER_NAMES",
    "CSRGraph",
    "CentralComplex",
    "ConnectomeController",
    "DescendingReadout",
    "EonBridgeSubstrate",
    "FullCNSSubstrate",
    "LIFNetwork",
    "LIFParams",
    "MLPController",
    "NeuralSubstrate",
    "Plasticity",
    "RandomController",
    "ShiuSubstrate",
    "ShuffledController",
    "SparseKC",
    "SurrogateSubstrate",
    "TDAgent",
    "format_benchmark_table",
    "load_compiled_artifact",
    "make_substrate",
    "parity_check",
    "pearson_correlation",
    "run_benchmark",
    "surrogate_graph",
    "uniform_random_graph",
]
