# core.math

Deterministic numeric primitives. Gate 1 ships `rng.py`: PCG64 (XSL-RR 128/64)
with partitioned streams derived from the master seed via SHA-256, unbiased
bounded integers, and a deterministic inverse-CDF Gaussian that avoids
platform-varying `libm` transcendental functions.

Must never: use the `random` module, share a stream across subsystems, or depend
on wall-clock time. Vector/tensor helpers land with Gate 2/3 in this package.
