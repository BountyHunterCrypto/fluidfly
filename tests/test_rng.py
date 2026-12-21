# SPDX-License-Identifier: Apache-2.0
"""RNG determinism, stream partitioning, and distribution tests."""
import math
import unittest

from core.math.rng import (
    MASK64,
    PCG64,
    RngStreams,
    _ln_deterministic,
    derive_stream,
)


class RngTests(unittest.TestCase):
    def test_pcg64_locked_vector(self):
        # Locked regression vector for raw PCG64(seed_state=42, seed_inc=54).
        # This pins the algorithm (advance-then-output XSL-RR 128/64).
        p = PCG64(42, 54)
        self.assertEqual(
            [p.next_u64() for _ in range(4)],
            [9705778491962043240, 1370407407632858425, 11774395822783136600, 17944889938176486912],
        )

    def test_derived_stream_locked_vector(self):
        s = derive_stream(42, "sim")
        self.assertEqual(
            [s.next_u64() for _ in range(4)],
            [9683072482682326806, 14537938516994249242, 15994361648706669123, 17800480628961211657],
        )

    def test_same_seed_and_name_reproduces_exactly(self):
        a, b = derive_stream(42, "agents"), derive_stream(42, "agents")
        self.assertEqual([a.next_u64() for _ in range(50)], [b.next_u64() for _ in range(50)])

    def test_streams_are_partitioned(self):
        base, other = RngStreams(42), RngStreams(42)
        expected = [base.get("agents").next_u64() for _ in range(8)]
        # Burn draws on a different stream; "agents" must be unaffected.
        for _ in range(200):
            other.get("field").next_u64()
        self.assertEqual(expected, [other.get("agents").next_u64() for _ in range(8)])
        self.assertNotEqual(RngStreams(42).get("agents").next_u64(),
                            RngStreams(42).get("field").next_u64())
        self.assertNotEqual(RngStreams(42).get("agents").next_u64(),
                            RngStreams(43).get("agents").next_u64())

    def test_f64_and_bounded_ranges(self):
        rng = derive_stream(7, "test")
        vals = [rng.next_f64() for _ in range(2000)]
        self.assertTrue(all(0.0 <= v < 1.0 for v in vals))
        self.assertGreater(sum(vals) / len(vals), 0.45)
        self.assertLess(sum(vals) / len(vals), 0.55)
        draws = [rng.next_bounded(7) for _ in range(500)]
        self.assertTrue(all(0 <= d < 7 for d in draws))
        self.assertEqual(set(draws), set(range(7)))
        with self.assertRaises(ValueError):
            rng.next_bounded(0)
        with self.assertRaises(ValueError):
            rng.next_bounded(-3)

    def test_gaussian_moments_and_determinism(self):
        a, b = derive_stream(123, "gauss"), derive_stream(123, "gauss")
        xs = [a.next_gauss() for _ in range(20000)]
        ys = [b.next_gauss() for _ in range(10)]
        self.assertEqual(xs[:10], ys)
        mean = sum(xs) / len(xs)
        var = sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)
        self.assertAlmostEqual(mean, 0.0, delta=0.03)
        self.assertAlmostEqual(var, 1.0, delta=0.05)
        self.assertTrue(all(math.isfinite(x) for x in xs))
        # Symmetry sanity: sign balance near 50/50.
        positive_fraction = sum(1 for x in xs if x > 0.0) / len(xs)
        self.assertAlmostEqual(positive_fraction, 0.5, delta=0.02)

    def test_state_roundtrip(self):
        rng = derive_stream(42, "state")
        for _ in range(10):
            rng.next_u64()
        snap = rng.state_dict()
        expected = [rng.next_u64() for _ in range(10)]
        restored = PCG64.from_state_dict(snap)
        self.assertEqual(expected, [restored.next_u64() for _ in range(10)])
        streams = RngStreams(42)
        streams.get("agents").next_u64()
        streams.get("field").next_u64()
        snap = streams.snapshot()
        expected = [streams.get("agents").next_u64() for _ in range(5)]
        streams.restore(snap)
        self.assertEqual(expected, [streams.get("agents").next_u64() for _ in range(5)])

    def test_deterministic_ln_matches_math_log(self):
        for x in (1e-9, 0.001, 0.1, 0.5, 1.0, 2.0, 10.0, 1e6, 1e12):
            self.assertAlmostEqual(_ln_deterministic(x), math.log(x), delta=1e-12)
        with self.assertRaises(ValueError):
            _ln_deterministic(0.0)

    def test_seed_validation(self):
        with self.assertRaises(ValueError):
            derive_stream(-1, "x")
        with self.assertRaises(ValueError):
            derive_stream(MASK64 + 1, "x")
        with self.assertRaises(ValueError):
            derive_stream(1, "")
        with self.assertRaises(ValueError):
            derive_stream(1, "bad|name")


if __name__ == "__main__":
    unittest.main()
