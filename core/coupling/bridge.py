# SPDX-License-Identifier: Apache-2.0
"""Swappable sensor/readout bridge implementations (GATES X1-X3).

X1 — sensory state to neuron drive/features::

    linear     : y_i = sensory_gain * s_i + bias
    saturating : y_i = sensory_gain * s_i / (1 + |s_i|) + bias

X2 — descending readout to body-force command (lattice force units)::

    linear     : a_k = readout_gain * r_k
    saturating : a_k = readout_gain * r_k / (1 + |r_k|)

The selected bridge name comes from ``coupling.bridge`` in the parameter file;
core never hardcodes one implementation. Both mappings are parameterized and
documented in `core/coupling/README.md`.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from typing import List, Sequence, Tuple

__all__ = ["Bridge", "LinearBridge", "SaturatingBridge", "make_bridge"]


class Bridge(ABC):
    """Interface for sensory-input and actuator-output mapping."""

    name: str = "abstract"

    def __init__(self, sensory_gain: float = 1.0, readout_gain: float = 1.0, bias: float = 0.0):
        for label, value in (("sensory_gain", sensory_gain), ("readout_gain", readout_gain), ("bias", bias)):
            if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
                raise ValueError(f"{label} must be finite")
        if sensory_gain < 0.0 or readout_gain < 0.0:
            raise ValueError("gains must be >= 0")
        self.sensory_gain = float(sensory_gain)
        self.readout_gain = float(readout_gain)
        self.bias = float(bias)

    @abstractmethod
    def sensors_to_features(self, sensors: Sequence[float]) -> List[float]:
        """Map raw sensory values to brain input features (X1)."""
        raise NotImplementedError

    @abstractmethod
    def readout_to_force(self, readout: Sequence[float]) -> Tuple[float, float, float]:
        """Map a 3-vector descending readout to a body-force command (X2)."""
        raise NotImplementedError

    def state_dict(self) -> dict:
        """Return JSON-serializable bridge parameters."""
        return {"name": self.name, "sensory_gain": self.sensory_gain,
                "readout_gain": self.readout_gain, "bias": self.bias}


class LinearBridge(Bridge):
    """Linear, unsaturated bridge."""

    name = "linear"

    def sensors_to_features(self, sensors: Sequence[float]) -> List[float]:
        """Map sensors to features with ``sensory_gain * s + bias``."""
        out = []
        for s in sensors:
            if not math.isfinite(float(s)):
                raise ValueError("sensors must be finite")
            out.append(self.sensory_gain * float(s) + self.bias)
        return out

    def readout_to_force(self, readout: Sequence[float]) -> Tuple[float, float, float]:
        """Scale the 3-vector readout by ``readout_gain``."""
        if len(readout) != 3:
            raise ValueError("readout must have three components")
        vals = []
        for r in readout:
            if not math.isfinite(float(r)):
                raise ValueError("readout must be finite")
            vals.append(self.readout_gain * float(r))
        return vals[0], vals[1], vals[2]


class SaturatingBridge(Bridge):
    """Rational saturating bridge (no libm transcendentals)."""

    name = "saturating"

    def sensors_to_features(self, sensors: Sequence[float]) -> List[float]:
        """Map sensors through the rational saturation ``x / (1 + |x|)``."""
        out = []
        for s in sensors:
            if not math.isfinite(float(s)):
                raise ValueError("sensors must be finite")
            x = float(s)
            out.append(self.sensory_gain * (x / (1.0 + abs(x))) + self.bias)
        return out

    def readout_to_force(self, readout: Sequence[float]) -> Tuple[float, float, float]:
        """Map the readout through the rational saturation and readout gain."""
        if len(readout) != 3:
            raise ValueError("readout must have three components")
        vals = []
        for r in readout:
            if not math.isfinite(float(r)):
                raise ValueError("readout must be finite")
            x = float(r)
            vals.append(self.readout_gain * (x / (1.0 + abs(x))))
        return vals[0], vals[1], vals[2]


def make_bridge(name: str, sensory_gain: float = 1.0, readout_gain: float = 1.0,
                bias: float = 0.0) -> Bridge:
    """Construct the bridge selected by ``coupling.bridge``."""
    if name == "linear":
        return LinearBridge(sensory_gain, readout_gain, bias)
    if name == "saturating":
        return SaturatingBridge(sensory_gain, readout_gain, bias)
    raise ValueError(f"unknown bridge {name!r}; expected 'linear' or 'saturating'")
