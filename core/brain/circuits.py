# SPDX-License-Identifier: Apache-2.0
"""Insect-inspired subcircuits and the brain controller (Gate 3).

Subcircuits
-----------
- ``SparseKC``        : k-of-n Kenyon-cell sparse code used as a novelty detector.
- ``CentralComplex``  : heading vector integrator (unit vector, rotation via
  normalization; no libm trig calls).
- ``TDAgent``         : linear TD(lambda) value learner with eligibility traces.
- ``DescendingReadout``: linear map from population firing rates to a 3-vector
  actuator.
- ``BrainController`` : orchestrates substrate + subcircuits at the 240 Hz brain
  clock and exposes a reward hook driven only by delivery outcomes.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

from core.math import PCG64

from .plasticity import Plasticity
from .substrate import NeuralSubstrate

__all__ = ["SparseKC", "CentralComplex", "TDAgent", "DescendingReadout", "BrainController"]


class SparseKC:
    """Sparse k-of-n Kenyon-cell code and novelty detector."""

    def __init__(self, n_cells: int, k: int, input_dim: int, rng: PCG64):
        if not isinstance(n_cells, int) or isinstance(n_cells, bool) or n_cells < 1:
            raise ValueError("n_cells must be an integer >= 1")
        if not isinstance(k, int) or isinstance(k, bool) or not (1 <= k <= n_cells):
            raise ValueError("k must be in [1, n_cells]")
        if not isinstance(input_dim, int) or isinstance(input_dim, bool) or input_dim < 1:
            raise ValueError("input_dim must be an integer >= 1")
        self.n_cells = n_cells
        self.k = k
        self.input_dim = input_dim
        scale = 1.0 / math.sqrt(input_dim)
        self.weights = [[rng.next_gauss() * scale for _ in range(input_dim)] for _ in range(n_cells)]
        self.bias = [rng.next_gauss() * 0.1 for _ in range(n_cells)]
        self.last_active: List[int] = []
        self.last_novelty = 1.0

    def encode(self, features: Sequence[float]) -> List[int]:
        """Return the k most activated Kenyon-cell indices (sorted ascending)."""
        if len(features) != self.input_dim:
            raise ValueError(f"expected {self.input_dim} features, got {len(features)}")
        scores = []
        for j in range(self.n_cells):
            row = self.weights[j]
            s = self.bias[j]
            for i in range(self.input_dim):
                s += row[i] * float(features[i])
            scores.append((s, -j))
        # Highest score wins; ties break toward lower index via -j.
        top = sorted(scores, reverse=True)[: self.k]
        return sorted(-neg_j for _, neg_j in top)

    def novelty(self, features: Sequence[float]) -> float:
        """1.0 for the first pattern, else 1 - Jaccard(active, previous)."""
        active = self.encode(features)
        if not self.last_active:
            nov = 1.0
        else:
            a = set(active)
            b = set(self.last_active)
            union = len(a | b)
            nov = 1.0 - (len(a & b) / union if union else 1.0)
        self.last_active = active
        self.last_novelty = nov
        return nov

    def reset(self) -> None:
        """Clear the previous active pattern and novelty memory."""
        self.last_active = []
        self.last_novelty = 1.0

    def state_dict(self) -> Dict[str, object]:
        """Return JSON-serializable circuit state."""
        return {"last_active": list(self.last_active), "last_novelty": self.last_novelty}


class CentralComplex:
    """Heading integrator: a unit vector rotated by a turn command."""

    def __init__(self, initial_heading: Tuple[float, float] = (1.0, 0.0)):
        hx, hy = float(initial_heading[0]), float(initial_heading[1])
        m = math.hypot(hx, hy)
        if m < 1e-12:
            raise ValueError("initial heading must be non-zero")
        self.hx, self.hy = hx / m, hy / m

    def turn(self, omega_rad_s: float, dt_s: float) -> Tuple[float, float]:
        """Rotate heading by ``omega*dt`` using sub-stepped Euler + normalize."""
        if not (math.isfinite(omega_rad_s) and math.isfinite(dt_s)) or dt_s < 0.0:
            raise ValueError("omega_rad_s must be finite and dt_s finite >= 0")
        angle = float(omega_rad_s) * float(dt_s)
        steps = max(1, int(abs(angle) / 0.05) + 1)
        step = angle / steps
        for _ in range(steps):
            hx = self.hx - step * self.hy
            hy = self.hy + step * self.hx
            m = math.hypot(hx, hy)
            self.hx, self.hy = hx / m, hy / m
        return self.hx, self.hy

    def heading(self) -> Tuple[float, float]:
        """Return the current unit heading vector ``(hx, hy)``."""
        return self.hx, self.hy

    def state_dict(self) -> Dict[str, float]:
        """Return JSON-serializable heading state."""
        return {"hx": self.hx, "hy": self.hy}


class TDAgent:
    """Linear TD(lambda) learner with eligibility traces."""

    def __init__(self, n_features: int, eta: float = 0.01, gamma: float = 0.92,
                 lam: float = 0.9):
        if not isinstance(n_features, int) or isinstance(n_features, bool) or n_features < 1:
            raise ValueError("n_features must be an integer >= 1")
        if not (math.isfinite(eta) and eta >= 0.0):
            raise ValueError("eta must be finite and >= 0")
        if not (0.0 <= gamma <= 1.0):
            raise ValueError("gamma must be in [0, 1]")
        if not (0.0 <= lam <= 1.0):
            raise ValueError("lambda must be in [0, 1]")
        self.n_features = n_features
        self.eta = float(eta)
        self.gamma = float(gamma)
        self.lam = float(lam)
        self.weights = [0.0] * n_features
        self.bias = 0.0
        self.eligibility = [0.0] * n_features
        self.bias_eligibility = 0.0
        self.last_delta = 0.0
        self.updates = 0

    def value(self, features: Sequence[float]) -> float:
        """Return the linear value estimate for ``features``."""
        if len(features) != self.n_features:
            raise ValueError("feature length mismatch")
        total = self.bias
        for w, x in zip(self.weights, features):
            total += w * float(x)
        return total

    def update(self, features: Sequence[float], reward: float, next_features: Sequence[float]) -> float:
        """TD(lambda) update; returns the TD error ``delta``."""
        if len(features) != self.n_features or len(next_features) != self.n_features:
            raise ValueError("feature length mismatch")
        if not (math.isfinite(reward) and math.isfinite(self.eta)):
            raise ValueError("reward must be finite")
        v = self.value(features)
        v_next = self.value(next_features)
        delta = float(reward) + self.gamma * v_next - v
        gl = self.gamma * self.lam
        for i in range(self.n_features):
            self.eligibility[i] = gl * self.eligibility[i] + float(features[i])
        self.bias_eligibility = gl * self.bias_eligibility + 1.0
        for i in range(self.n_features):
            self.weights[i] += self.eta * delta * self.eligibility[i]
        self.bias += self.eta * delta * self.bias_eligibility
        self.last_delta = delta
        self.updates += 1
        return delta

    def reset_traces(self) -> None:
        """Zero eligibility traces without changing learned weights."""
        self.eligibility = [0.0] * self.n_features
        self.bias_eligibility = 0.0

    def state_dict(self) -> Dict[str, object]:
        """Return JSON-serializable learner state."""
        return {
            "weights": list(self.weights), "bias": self.bias,
            "eligibility": list(self.eligibility), "bias_eligibility": self.bias_eligibility,
            "last_delta": self.last_delta, "updates": self.updates,
        }

    def restore(self, state: Dict[str, object]) -> None:
        """Restore learner state produced by :meth:`state_dict`."""
        self.weights = [float(x) for x in state["weights"]]  # type: ignore[index]
        self.bias = float(state["bias"])  # type: ignore[arg-type]
        self.eligibility = [float(x) for x in state["eligibility"]]  # type: ignore[index]
        self.bias_eligibility = float(state["bias_eligibility"])  # type: ignore[arg-type]
        self.last_delta = float(state["last_delta"])  # type: ignore[arg-type]
        self.updates = int(state["updates"])  # type: ignore[arg-type]


class DescendingReadout:
    """Linear map from population firing rates to a 3D actuator vector."""

    def __init__(self, n_neurons: int, rng: PCG64, gain: float = 1.0):
        if not isinstance(n_neurons, int) or isinstance(n_neurons, bool) or n_neurons < 1:
            raise ValueError("n_neurons must be an integer >= 1")
        if not (math.isfinite(gain) and gain >= 0.0):
            raise ValueError("gain must be finite and >= 0")
        self.n_neurons = n_neurons
        self.gain = float(gain)
        scale = 1.0 / math.sqrt(n_neurons)
        self.weights = [[rng.next_gauss() * scale for _ in range(n_neurons)] for _ in range(3)]
        self.last_actuator = [0.0, 0.0, 0.0]

    def actuator(self, spike_counts: Sequence[int], time_s: float) -> List[float]:
        """Map spike counts to a 3D actuator vector scaled by rate and gain."""
        if len(spike_counts) != self.n_neurons:
            raise ValueError("spike count length mismatch")
        if time_s <= 0.0:
            return [0.0, 0.0, 0.0]
        inv_t = self.gain / time_s
        out = []
        for k in range(3):
            row = self.weights[k]
            total = 0.0
            for j in range(self.n_neurons):
                if spike_counts[j]:
                    total += row[j] * spike_counts[j]
            out.append(total * inv_t)
        self.last_actuator = out
        return list(out)


class BrainController:
    """Substrate + subcircuits wired into one deterministic brain loop."""

    def __init__(self, substrate: NeuralSubstrate, rng: PCG64, *,
                 sensory_dim: int = 6, kc_cells: int = 64, kc_k: int = 6,
                 clock_hz: float = 240.0, drive_gain: float = 1.0,
                 sensory_gain: float = 1.0, readout_gain: float = 1.0,
                 plasticity_enabled: bool = False,
                 reward_gamma: float = 0.92, reward_lambda: float = 0.9,
                 reward_eta: float = 0.01, turn_gain: float = 1.0):
        if not isinstance(substrate, NeuralSubstrate):
            raise TypeError("substrate must be a NeuralSubstrate")
        if sensory_dim < 1:
            raise ValueError("sensory_dim must be >= 1")
        self.substrate = substrate
        self.rng = rng
        self.sensory_dim = int(sensory_dim)
        self.clock_hz = float(clock_hz)
        self.brain_dt_s = 1.0 / self.clock_hz
        self.drive_gain = float(drive_gain)
        self.sensory_gain = float(sensory_gain)
        self.turn_gain = float(turn_gain)
        self.n_neurons = substrate.n_neurons
        self.kc = SparseKC(kc_cells, kc_k, sensory_dim, rng)
        self.complex = CentralComplex()
        self.td = TDAgent(sensory_dim + 1, eta=reward_eta, gamma=reward_gamma, lam=reward_lambda)
        self.readout = DescendingReadout(self.n_neurons, rng, gain=readout_gain)
        # Sparse sensor-to-neuron drive map for the first <= 64 neurons.
        driven = min(self.n_neurons, 64)
        scale = 1.0 / math.sqrt(sensory_dim)
        self.drive_weights = [[rng.next_gauss() * scale for _ in range(sensory_dim)] for _ in range(driven)]
        self.driven_neurons = driven
        self.plasticity = Plasticity(substrate.graph) if plasticity_enabled else None
        self.plasticity_enabled = bool(plasticity_enabled)
        self.steps = 0
        self.last_spikes: List[int] = []
        self.last_features: Optional[List[float]] = None
        self.last_output = {"actuator": [0.0, 0.0, 0.0], "novelty": 1.0,
                            "heading": [1.0, 0.0], "spikes": 0, "value": 0.0}
        self.total_reward = 0.0

    def _drive(self, features: Sequence[float]) -> List[float]:
        # brain.drive_gain is in mV/s per unit weighted sensory feature.
        gain = self.drive_gain * self.sensory_gain
        drive = [0.0] * self.n_neurons
        for j in range(self.driven_neurons):
            row = self.drive_weights[j]
            s = 0.0
            for i in range(self.sensory_dim):
                s += row[i] * float(features[i])
            drive[j] = s * gain
        return drive

    def step(self, features: Sequence[float]) -> Dict[str, object]:
        """Advance one brain-clock step on sensory features; returns diagnostics."""
        if len(features) != self.sensory_dim:
            raise ValueError(f"expected {self.sensory_dim} sensory features, got {len(features)}")
        if any(not math.isfinite(float(v)) for v in features):
            raise ValueError("sensory features must be finite")
        feats = [float(v) for v in features]
        novelty = self.kc.novelty(feats)
        drive = self._drive(feats)
        spikes = self.substrate.step(drive)
        if self.plasticity is not None:
            self.plasticity.step(spikes, spikes)
        actuator = self.readout.actuator(self.substrate.spike_counts(), self.substrate.time_s)
        heading = self.complex.turn(actuator[0] * self.turn_gain, self.brain_dt_s)
        state = feats + [novelty]
        value = self.td.value(state)
        self.last_features = state
        self.last_spikes = spikes
        self.steps += 1
        out = {
            "actuator": actuator,
            "novelty": novelty,
            "heading": [heading[0], heading[1]],
            "spikes": len(spikes),
            "value": value,
        }
        self.last_output = out
        return out

    def reinforce(self, reward: float, next_features: Optional[Sequence[float]] = None) -> float:
        """Apply a delivery reward via TD(lambda); returns the TD error."""
        if self.last_features is None:
            raise RuntimeError("reinforce called before any brain step")
        if next_features is None:
            next_state = self.last_features
        else:
            feats = [float(v) for v in next_features]
            next_state = feats + [self.kc.novelty(feats)]
        delta = self.td.update(self.last_features, float(reward), next_state)
        self.total_reward += float(reward)
        return delta

    def reset(self) -> None:
        """Reset substrate, subcircuits, traces, and accumulated reward."""
        self.substrate.reset()
        self.kc.reset()
        self.complex = CentralComplex()
        self.td = TDAgent(self.sensory_dim + 1, eta=self.td.eta, gamma=self.td.gamma, lam=self.td.lam)
        self.readout.last_actuator = [0.0, 0.0, 0.0]
        self.steps = 0
        self.last_spikes = []
        self.last_features = None
        self.total_reward = 0.0
        self.last_output = {"actuator": [0.0, 0.0, 0.0], "novelty": 1.0,
                            "heading": [1.0, 0.0], "spikes": 0, "value": 0.0}

    def state_dict(self) -> Dict[str, object]:
        """Return JSON-serializable controller state for snapshots."""
        return {
            "steps": self.steps,
            "substrate": self.substrate.state_dict(),
            "kc": self.kc.state_dict(),
            "complex": self.complex.state_dict(),
            "td": self.td.state_dict(),
            "last_features": list(self.last_features) if self.last_features is not None else None,
            "last_output": self.last_output,
            "total_reward": self.total_reward,
            "plasticity_enabled": self.plasticity_enabled,
            "plasticity": self.plasticity.state_dict() if self.plasticity is not None else None,
        }

    def restore(self, state: Dict[str, object]) -> None:
        """Restore controller state produced by :meth:`state_dict`."""
        self.steps = int(state["steps"])  # type: ignore[arg-type]
        self.substrate.restore(state["substrate"])  # type: ignore[arg-type]
        if self.plasticity is not None and state.get("plasticity") is not None:
            self.plasticity.restore(state["plasticity"])
        kc = state["kc"]  # type: ignore[index]
        self.kc.last_active = [int(x) for x in kc["last_active"]]
        self.kc.last_novelty = float(kc["last_novelty"])
        cc = state["complex"]  # type: ignore[index]
        self.complex.hx = float(cc["hx"])
        self.complex.hy = float(cc["hy"])
        self.td.restore(state["td"])  # type: ignore[arg-type]
        lf = state.get("last_features")
        self.last_features = None if lf is None else [float(x) for x in lf]
        self.last_output = state["last_output"]  # type: ignore[assignment]
        self.total_reward = float(state["total_reward"])  # type: ignore[arg-type]
