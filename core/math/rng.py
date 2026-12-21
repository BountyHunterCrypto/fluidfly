# SPDX-License-Identifier: Apache-2.0
"""Deterministic PCG64 (XSL-RR 128/64) random streams.

Every random draw in FLUIDFLY comes from a named stream derived from the master
seed. Streams are independent: consuming draws from ``"agents"`` never changes
the sequence produced by ``"field"``.

Stream derivation (versioned, stable)::

    digest = SHA-256("fluidfly:rng:v1|" + decimal(master_seed) + "|" + name)
    seed_state = little_endian_uint128(digest[0:16])
    seed_inc   = little_endian_uint128(digest[16:32])

The generator is PCG64 with the published 128-bit multiplier and XSL-RR output
function. Output is taken after advancing the state, matching the reference
``pcg64_random_r`` order. All arithmetic is explicit 64/128-bit modular integer
arithmetic, so results are identical on every Python platform.

Gaussian variates use Acklam's inverse normal CDF with a software natural
logarithm built from ``math.frexp`` and a power series. The only libm call in
the Gaussian path is ``math.sqrt``, which IEEE-754 requires to be correctly
rounded. This avoids platform-varying ``log``/``sin``/``cos`` implementations.
"""
from __future__ import annotations

import hashlib
import math
from typing import Dict, Optional, Tuple

__all__ = [
    "MASK64",
    "MASK128",
    "PCG64_MULTIPLIER",
    "PCG64",
    "RngStreams",
    "derive_stream",
]

MASK64 = (1 << 64) - 1
MASK128 = (1 << 128) - 1
PCG64_MULTIPLIER = 0x2360ED051FC65DA44385DF649FCCF645
_DOMAIN = "fluidfly:rng:v1"
_TWO_POW_53 = 1 << 53
_LN2 = 0.6931471805599453


def _rotr64(value: int, rot: int) -> int:
    rot &= 63
    value &= MASK64
    if rot == 0:
        return value
    return ((value >> rot) | (value << (64 - rot))) & MASK64


def _ln_deterministic(x: float) -> float:
    """Natural log using only exact frexp and IEEE-754 arithmetic.

    For x = m * 2**e with m in [0.5, 1), ln(m) = 2 * sum_{k>=0} z^(2k+1)/(2k+1)
    with z = (m-1)/(m+1), |z| <= 1/3.
    """
    if not isinstance(x, (int, float)) or isinstance(x, bool):
        raise TypeError("x must be a real number")
    x = float(x)
    if not (x > 0.0) or not math.isfinite(x):
        raise ValueError("x must be finite and > 0")
    m, e = math.frexp(x)
    z = (m - 1.0) / (m + 1.0)
    z2 = z * z
    term = z
    total = 0.0
    k = 1
    while k < 200:
        add = term / k
        total += add
        if abs(add) < 1e-20:
            break
        term *= z2
        k += 2
    return 2.0 * total + e * _LN2


def _inverse_normal_cdf(p: float) -> float:
    """Acklam's rational approximation to the standard normal quantile.

    Absolute error is below ~1.2e-9, which is far below the precision needed by
    stochastic tracer forcing. Uses only arithmetic and math.sqrt.
    """
    if not (0.0 < p < 1.0):
        raise ValueError("p must lie strictly between 0 and 1")

    a = (-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
         1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00)
    b = (-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
         6.680131188771972e01, -1.328068155288572e01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
         -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
         3.754408661907416e00)

    plow = 0.02425
    phigh = 1.0 - plow
    if p < plow:
        q = math.sqrt(-2.0 * _ln_deterministic(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    if p <= phigh:
        q = p - 0.5
        r = q * q
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
               (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
    q = math.sqrt(-2.0 * _ln_deterministic(1.0 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
           ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)


class PCG64:
    """PCG64 XSL-RR 128/64 generator with explicit serializable state."""

    __slots__ = ("state", "inc")

    def __init__(self, seed_state: int, seed_inc: int):
        if not isinstance(seed_state, int) or not isinstance(seed_inc, int):
            raise TypeError("seed_state and seed_inc must be integers")
        self.state = 0
        self.inc = ((seed_inc << 1) | 1) & MASK128
        self._advance()
        self.state = (self.state + (seed_state & MASK128)) & MASK128
        self._advance()

    def _advance(self) -> None:
        self.state = (self.state * PCG64_MULTIPLIER + self.inc) & MASK128

    def next_u64(self) -> int:
        """Advance and return the next unsigned 64-bit output."""
        self._advance()
        x = ((self.state >> 64) ^ self.state) & MASK64
        rot = (self.state >> 122) & 63
        return _rotr64(x, rot)

    def next_f64(self) -> float:
        """Uniform double in [0, 1) built from the top 53 bits."""
        return (self.next_u64() >> 11) * (1.0 / _TWO_POW_53)

    def next_bounded(self, n: int) -> int:
        """Unbiased integer in [0, n) via rejection sampling."""
        if not isinstance(n, int) or isinstance(n, bool):
            raise TypeError("n must be an integer")
        if n <= 0:
            raise ValueError("n must be > 0")
        if n > (1 << 64):
            raise ValueError("n must be <= 2**64")
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            draw = self.next_u64()
            if draw < limit:
                return draw % n

    def next_gauss(self) -> float:
        """Standard normal variate (deterministic inverse-CDF method)."""
        u = ((self.next_u64() >> 11) + 0.5) * (1.0 / _TWO_POW_53)
        return _inverse_normal_cdf(u)

    def state_dict(self) -> Dict[str, int]:
        """Return the full generator state as JSON-safe integers."""
        return {"state": self.state, "inc": self.inc}

    @classmethod
    def from_state_dict(cls, state: Dict[str, int]) -> "PCG64":
        """Restore a generator from :meth:`state_dict` output."""
        obj = cls.__new__(cls)
        obj.state = int(state["state"]) & MASK128
        obj.inc = int(state["inc"]) & MASK128
        if (obj.inc & 1) == 0:
            raise ValueError("PCG64 increment must be odd")
        return obj

    def __repr__(self) -> str:  # pragma: no cover - diagnostic only
        return f"PCG64(state=0x{self.state:032x}, inc=0x{self.inc:032x})"


def derive_stream(master_seed: int, name: str) -> PCG64:
    """Derive an independent PCG64 stream for ``name`` from ``master_seed``."""
    if not isinstance(master_seed, int) or isinstance(master_seed, bool):
        raise TypeError("master_seed must be an integer")
    if not (0 <= master_seed <= MASK64):
        raise ValueError("master_seed must be in [0, 2**64 - 1]")
    if not isinstance(name, str) or not name:
        raise ValueError("stream name must be a non-empty string")
    if any(ch in name for ch in "|\r\n"):
        raise ValueError("stream name must not contain '|' or newlines")
    material = f"{_DOMAIN}|{master_seed}|{name}".encode("ascii")
    digest = hashlib.sha256(material).digest()
    seed_state = int.from_bytes(digest[0:16], "little")
    seed_inc = int.from_bytes(digest[16:32], "little")
    return PCG64(seed_state, seed_inc)


class RngStreams:
    """Registry of named, independent streams owned by one simulation."""

    def __init__(self, master_seed: int):
        if not isinstance(master_seed, int) or isinstance(master_seed, bool):
            raise TypeError("master_seed must be an integer")
        if not (0 <= master_seed <= MASK64):
            raise ValueError("master_seed must be in [0, 2**64 - 1]")
        self.master_seed = master_seed
        self._streams: Dict[str, PCG64] = {}

    def get(self, name: str) -> PCG64:
        """Return the stream registered under ``name``, creating it on first use."""
        if name not in self._streams:
            self._streams[name] = derive_stream(self.master_seed, name)
        return self._streams[name]

    def names(self) -> Tuple[str, ...]:
        """Return the names of streams that have been materialized so far."""
        return tuple(sorted(self._streams))

    def snapshot(self) -> Dict[str, Dict[str, int]]:
        """Return a JSON-safe snapshot of every materialized stream."""
        return {name: stream.state_dict() for name, stream in sorted(self._streams.items())}

    def restore(self, snapshot: Dict[str, Dict[str, int]]) -> None:
        """Restore stream states from :meth:`snapshot` output."""
        restored: Dict[str, PCG64] = {}
        for name, state in snapshot.items():
            restored[name] = PCG64.from_state_dict(state)
        self._streams = restored
