# SPDX-License-Identifier: Apache-2.0
"""Gate 3 brain tests: B1-B9, substrate conformance, fan-in A/B, tier consistency."""
from __future__ import annotations

import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

from core.brain import (
    BACKENDS,
    BrainClock,
    BrainController,
    CSRGraph,
    CentralComplex,
    EonBridgeSubstrate,
    FullCNSSubstrate,
    LIFNetwork,
    LIFParams,
    NeuralSubstrate,
    Plasticity,
    ShiuSubstrate,
    SparseKC,
    SurrogateSubstrate,
    TDAgent,
    load_compiled_artifact,
    make_substrate,
    parity_check,
    pearson_correlation,
    surrogate_graph,
)
from core.config import ConfigError, load_config, validate_config
from core.math import derive_stream
from core.sim import Engine

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


def _drive(n, every=4, value=900.0):
    d = [0.0] * n
    for i in range(0, n, every):
        d[i] = value
    return d


class GraphTests(unittest.TestCase):
    def test_surrogate_normalization_and_fan_in(self):
        rng = derive_stream(10, "graph")
        g = surrogate_graph(32, 4.0, rng)
        self.assertEqual(g.n_neurons, 32)
        self.assertGreater(g.nnz, 0)
        sums = g.fan_in_sums()
        self.assertTrue(any(s > 0.0 for s in sums))
        for s in sums:
            self.assertTrue(s == 0.0 or abs(s - 1.0) < 1e-12)
        raw = CSRGraph(g.n_neurons, g.indptr, g.indices, [w * 100.0 for w in g.weights])
        self.assertGreater(max(raw.fan_in_sums()), 50.0)
        norm = raw.normalize_fan_in(1.0)
        for s in norm.fan_in_sums():
            self.assertTrue(s == 0.0 or abs(s - 1.0) < 1e-12)

    def test_shuffled_wiring_preserves_degrees_and_differs(self):
        g = surrogate_graph(40, 4.0, derive_stream(11, "graph"))
        sh = g.shuffled_wiring(derive_stream(12, "shuffle"))
        self.assertEqual(sh.n_neurons, g.n_neurons)
        self.assertEqual(sh.nnz, g.nnz)
        self.assertEqual(sh.degree_sequences(), g.degree_sequences())
        self.assertNotEqual((sh.indices, sh.weights), (g.indices, g.weights))

    def test_from_edges_and_validation(self):
        g = CSRGraph.from_edges(3, [(0, 1, 1.0), (0, 1, 0.5), (2, 0, -2.0)])
        self.assertEqual(g.nnz, 2)
        self.assertEqual(g.indices, [2, 0])
        self.assertEqual(g.weights, [-2.0, 1.5])
        with self.assertRaises(ValueError):
            CSRGraph.from_edges(2, [(0, 2, 1.0)])
        with self.assertRaises(ValueError):
            CSRGraph.from_edges(2, [(0, 1, float("nan"))])
        with self.assertRaises(ValueError):
            CSRGraph(2, [0, 1], [0], [1.0, 2.0])

    def test_compiled_artifact_loader_when_present(self):
        art = ROOT / "artifacts" / "compiled" / "flywire_v783_n20000"
        if not (art / "shard_00000" / "csr_indptr.bin").exists():
            self.skipTest("compiled FlyWire artifact not present (bundle not pulled)")
        g = load_compiled_artifact(art)
        self.assertEqual(g.n_neurons, 20000)
        self.assertEqual(g.nnz, 318232)
        self.assertEqual(g.indptr[0], 0)
        self.assertEqual(g.indptr[-1], g.nnz)

    def test_engine_full_cns_loads_artifact_from_config(self):
        with tempfile.TemporaryDirectory() as tmp_name:
            art = Path(tmp_name) / "tiny_artifact"
            shard = art / "shard_00000"
            shard.mkdir(parents=True)
            # 8 neurons; post 1 receives from pre 0 (1.0) and pre 2 (-0.5); post 5 from pre 1 (0.25).
            indptr = [0, 0, 2, 2, 2, 2, 3, 3, 3]
            indices = [0, 2, 1]
            weights = [1.0, -0.5, 0.25]
            (shard / "csr_indptr.bin").write_bytes(struct.pack(f"<{len(indptr)}i", *indptr))
            (shard / "csr_indices.bin").write_bytes(struct.pack(f"<{len(indices)}i", *indices))
            (shard / "csr_data.bin").write_bytes(struct.pack(f"<{len(weights)}f", *weights))
            (shard / "meta.json").write_text(json.dumps({
                "compile_config": {"n_neurons": 8},
                "nnz": len(indices),
            }), encoding="utf-8")
            raw = json.loads(PARAMS.read_text(encoding="utf-8"))
            raw["brain"].update({"enabled": True, "backend": "full-cns",
                                 "full_cns_artifact": str(art)})
            cfg = validate_config(raw)
            self.assertEqual(cfg.brain.full_cns_artifact, str(art))
            engine = Engine(cfg)
            sub = engine.brain.substrate
            self.assertEqual(sub.name, "full-cns")
            self.assertEqual(sub.n_neurons, 8)
            self.assertEqual(sub.graph.nnz, 3)
            # Deterministic graph load: a second engine produces the same state hash.
            engine2 = Engine(cfg)
            self.assertEqual(engine.brain.substrate.graph.state_hash(),
                             engine2.brain.substrate.graph.state_hash())
            raw["brain"]["full_cns_artifact"] = str(Path(tmp_name) / "missing")
            with self.assertRaises(FileNotFoundError):
                Engine(validate_config(raw))


class LIFTests(unittest.TestCase):
    def test_params_validation(self):
        with self.assertRaises(ValueError):
            LIFParams(dt_s=0.0).validate()
        with self.assertRaises(ValueError):
            LIFParams(v_threshold_mv=-60.0).validate()
        with self.assertRaises(ValueError):
            LIFParams(mode="magic").validate()

    def test_single_neuron_spike_and_refractory(self):
        g = CSRGraph(1, [0, 0], [], [])
        net = LIFNetwork(g, LIFParams(refractory_s=0.01))
        drive = [100000.0]
        spikes = []
        for _ in range(4):
            spikes.append(net.step(drive))
        self.assertIn(0, spikes[0])
        # 10 ms refractory from the spike at t=4.17 ms blocks steps at 8.33 and 12.5 ms.
        self.assertNotIn(0, spikes[1])
        self.assertNotIn(0, spikes[2])
        self.assertIn(0, spikes[3])
        self.assertEqual(net.spike_counts[0], 2)

    def test_synaptic_propagation(self):
        g = CSRGraph.from_edges(2, [(0, 1, 1.0)])
        net = LIFNetwork(g, LIFParams(synaptic_gain_mv=60.0))
        drive = [100000.0, 0.0]
        for _ in range(5):
            net.step(drive)
        self.assertGreater(net.spike_counts[0], 0)
        self.assertGreater(net.spike_counts[1], 0)

    def test_state_roundtrip(self):
        g = surrogate_graph(16, 3.0, derive_stream(13, "graph"))
        net = LIFNetwork(g)
        for _ in range(5):
            net.step(_drive(16))
        snap = net.state_dict()
        a = [net.step(_drive(16)) for _ in range(5)]
        state_a = net.state_dict()
        net.restore(snap)
        b = [net.step(_drive(16)) for _ in range(5)]
        self.assertEqual(a, b)
        self.assertEqual(state_a, net.state_dict())


class BrainClockTests(unittest.TestCase):
    def test_240_hz_uniform_and_jittered(self):
        clock = BrainClock(240.0, 0.05)
        for _ in range(20):
            clock.advance(0.05)
        self.assertEqual(clock.steps_total, 240)
        jitter = BrainClock(240.0, 0.05)
        dts = ([0.01, 0.04, 0.02, 0.08] * 5) + ([0.05] * 5)
        self.assertAlmostEqual(sum(dts), 1.0, delta=1e-12)
        for dt in dts:
            jitter.advance(dt)
        self.assertGreaterEqual(jitter.steps_total, 239)
        self.assertLessEqual(jitter.steps_total, 241)
        self.assertLess(jitter.accumulator_s, 1.0 / 240.0 + 1e-12)
        with self.assertRaises(ValueError):
            BrainClock(0.0, 0.05)
        with self.assertRaises(ValueError):
            clock.advance(-0.01)


class BackendConformanceTests(unittest.TestCase):
    def test_four_backends_conform_to_neural_substrate(self):
        self.assertEqual(set(BACKENDS), {"surrogate", "shiu", "full-cns", "eon-bridge"})
        for backend in BACKENDS:
            with self.subTest(backend=backend):
                rng = derive_stream(21, "backend-" + backend)
                sub = make_substrate(backend, 24, rng, clock_hz=240.0, decimation_ms=15.0)
                self.assertIsInstance(sub, NeuralSubstrate)
                self.assertEqual(sub.name, backend)
                self.assertEqual(sub.n_neurons, 24)
                drive = _drive(24)
                spikes = []
                for _ in range(12):
                    spikes.extend(sub.step(drive))
                self.assertIsInstance(spikes, list)
                self.assertGreaterEqual(sub.total_spikes, 0)
                self.assertGreater(sub.time_s, 0.0)
                snap = sub.state_dict()
                a = [sub.step(drive) for _ in range(4)]
                state_a = sub.state_dict()
                sub.reset()
                self.assertEqual(sub.total_spikes, 0)
                sub.restore(snap)
                b = [sub.step(drive) for _ in range(4)]
                self.assertEqual(a, b)
                self.assertEqual(state_a, sub.state_dict())
                self.assertEqual(len(sub.rates_hz()), 24)
                self.assertEqual(len(sub.spike_counts()), 24)

    def test_full_cns_decimation_and_20k_subsample(self):
        rng = derive_stream(22, "fullcns")
        g = surrogate_graph(20000, 2.0, rng)
        sub = FullCNSSubstrate(g, decimation_ms=15.0, clock_hz=240.0)
        self.assertEqual(sub.n_neurons, 20000)
        self.assertEqual(sub.decimation_ms, 15.0)
        drive = [0.0] * 20000
        for i in range(0, 20000, 1000):
            drive[i] = 900.0
        for _ in range(10):
            sub.step(drive)
        self.assertEqual(sub.network_updates, 2)  # floor(41.67ms / 15ms)
        self.assertGreater(sub.time_s, 0.0)
        self.assertTrue(math.isfinite(sum(sub.rates_hz())))

    def test_cross_tier_consistency(self):
        rng = derive_stream(23, "tier")
        g = surrogate_graph(32, 4.0, rng)
        drive = _drive(32)
        shiu = ShiuSubstrate(g)
        full = FullCNSSubstrate(g, decimation_ms=15.0, clock_hz=240.0)
        sur = SurrogateSubstrate(32, derive_stream(24, "sur"), mean_degree=4.0)
        for _ in range(60):
            shiu.step(drive)
            full.step(drive)
            sur.step(drive)
        corr = pearson_correlation(shiu.rates_hz(), full.rates_hz())
        self.assertGreater(corr, 0.8)
        self.assertGreater(full.total_spikes, 0)
        self.assertGreater(sur.total_spikes, 0)

    def test_parity_eon_bridge_vs_shiu(self):
        g = surrogate_graph(48, 6.0, derive_stream(25, "parity"))
        result = parity_check(g, steps=30, seed=7)
        self.assertGreater(result["correlation"], 0.8)
        self.assertGreater(result["shiu_spikes"], 0)
        self.assertGreater(result["eon_spikes"], 0)


class FanInABTests(unittest.TestCase):
    def test_fan_in_normalization_beats_raw_and_raw_saturates(self):
        rng = derive_stream(26, "fanin")
        base = surrogate_graph(48, 6.0, rng)
        raw = CSRGraph(base.n_neurons, base.indptr, base.indices, [w * 100.0 for w in base.weights])
        norm = raw.normalize_fan_in(1.0)
        stim = list(range(4))
        drive = [0.0] * 48
        for i in stim:
            drive[i] = 900.0

        def run(sub):
            sub.reset()
            for _ in range(40):
                sub.step(drive)
            counts = sub.spike_counts()
            total = sum(counts)
            hits = sum(counts[i] for i in stim)
            active = sum(1 for c in counts if c > 0)
            return (hits / total if total else 0.0), max(sub.rates_hz()), active, total

        raw_sub = ShiuSubstrate(raw, normalize_fan_in=False)
        norm_sub = ShiuSubstrate(norm, normalize_fan_in=True)
        raw_score, raw_max_rate, raw_active, raw_total = run(raw_sub)
        norm_score, norm_max_rate, norm_active, norm_total = run(norm_sub)
        # If raw does not saturate, the A/B fixture is misconfigured.
        self.assertTrue(raw_max_rate >= 0.8 * 240.0 or raw_active >= 0.8 * 48,
                        f"raw did not saturate: rate={raw_max_rate} active={raw_active}")
        self.assertGreater(norm_score, raw_score + 0.2)
        self.assertGreater(norm_score, 0.5)
        self.assertGreater(norm_max_rate, 0.0)
        self.assertGreater(norm_total, 0)


class CircuitTests(unittest.TestCase):
    def test_sparse_kc_novelty(self):
        kc = SparseKC(64, 6, 4, derive_stream(31, "kc"))
        active = kc.encode([1.0, 0.0, 0.0, 0.0])
        self.assertEqual(len(active), 6)
        self.assertEqual(active, sorted(active))
        self.assertEqual(kc.novelty([1.0, 0.0, 0.0, 0.0]), 1.0)
        same = kc.novelty([1.0, 0.0, 0.0, 0.0])
        self.assertLess(same, 0.2)
        novel = kc.novelty([0.0, 0.0, 1.0, 1.0])
        self.assertGreater(novel, 0.5)
        with self.assertRaises(ValueError):
            kc.encode([1.0, 2.0])

    def test_central_complex_heading(self):
        cc = CentralComplex((1.0, 0.0))
        self.assertEqual(cc.turn(0.0, 0.05), (1.0, 0.0))
        hx, hy = cc.turn(2.0, 0.5)  # 1 radian turn
        self.assertAlmostEqual(math.hypot(hx, hy), 1.0, delta=1e-12)
        self.assertAlmostEqual(hx, math.cos(1.0), delta=0.01)
        self.assertAlmostEqual(hy, math.sin(1.0), delta=0.01)
        hx2, hy2 = cc.turn(-2.0, 0.5)
        self.assertAlmostEqual(hx2, 1.0, delta=0.02)
        self.assertAlmostEqual(hy2, 0.0, delta=0.02)

    def test_td_lambda_update(self):
        td = TDAgent(3, eta=0.1, gamma=0.9, lam=0.5)
        self.assertEqual(td.value([1.0, 0.0, 0.0]), 0.0)
        delta = td.update([1.0, 0.0, 0.0], 1.0, [0.0, 1.0, 0.0])
        self.assertAlmostEqual(delta, 1.0, delta=1e-12)
        self.assertAlmostEqual(td.weights[0], 0.1, delta=1e-12)
        self.assertGreater(td.value([1.0, 0.0, 0.0]), 0.0)
        self.assertGreater(td.eligibility[0], 0.0)
        # Eligibility decays by gamma*lambda on the next update.
        td.update([0.0, 1.0, 0.0], 0.0, [0.0, 1.0, 0.0])
        self.assertAlmostEqual(td.eligibility[0], 0.9 * 0.5 * 1.0, delta=1e-12)
        with self.assertRaises(ValueError):
            TDAgent(0)

    def test_brain_controller_novelty_and_reward(self):
        rng = derive_stream(32, "brain")
        sub = SurrogateSubstrate(24, derive_stream(33, "sub"), mean_degree=4.0)
        ctrl = BrainController(sub, rng, sensory_dim=4, kc_cells=16, kc_k=4, drive_gain=2000.0)
        out1 = ctrl.step([0.2, 0.0, 0.0, 0.0])
        self.assertEqual(out1["novelty"], 1.0)
        out2 = ctrl.step([0.2, 0.0, 0.0, 0.0])
        self.assertLess(out2["novelty"], 0.2)
        self.assertEqual(len(out2["actuator"]), 3)
        self.assertAlmostEqual(math.hypot(*out2["heading"]), 1.0, delta=1e-12)
        delta = ctrl.reinforce(1.0, [0.2, 0.0, 0.0, 0.0])
        self.assertTrue(math.isfinite(delta))
        self.assertEqual(ctrl.td.updates, 1)
        snap = ctrl.state_dict()
        a = ctrl.step([0.0, 0.5, 0.0, 0.0])
        state_a = ctrl.state_dict()
        ctrl.restore(snap)
        b = ctrl.step([0.0, 0.5, 0.0, 0.0])
        self.assertEqual(a, b)
        self.assertEqual(state_a, ctrl.state_dict())
        with self.assertRaises(ValueError):
            ctrl.step([1.0])


class PlasticityAndDocsTests(unittest.TestCase):
    def test_plasticity_off_by_default_and_non_biological(self):
        cfg = load_config(PARAMS)
        self.assertFalse(cfg.brain.plasticity_enabled)
        self.assertTrue(Plasticity.NON_BIOLOGICAL)
        g = CSRGraph.from_edges(3, [(0, 1, 0.5), (1, 2, 0.5)])
        sub = SurrogateSubstrate(3, derive_stream(41, "p"), graph=g)
        ctrl = BrainController(sub, derive_stream(42, "p2"), sensory_dim=2)
        self.assertIsNone(ctrl.plasticity)
        enabled = BrainController(sub, derive_stream(42, "p2"), sensory_dim=2, plasticity_enabled=True)
        self.assertIsNotNone(enabled.plasticity)
        pl = Plasticity(g, lr=0.1)
        before = list(g.weights)
        changed = pl.step([0], [0])
        changed += pl.step([1], [1])
        changed += pl.step([0], [1])
        self.assertGreater(changed, 0)
        self.assertNotEqual(before, g.weights)
        readme = (ROOT / "core" / "brain" / "README.md").read_text(encoding="utf-8").lower()
        self.assertIn("non-biological", readme)

    def test_caveat_list_verbatim_in_every_backend_readme(self):
        main = (ROOT / "core" / "brain" / "README.md").read_text(encoding="utf-8")
        marker = "## Caveats (verbatim across every backend)"
        start = main.index(marker)
        end = main.index("Must never:", start)
        caveats = main[start:end].strip()
        for name in ("surrogate", "shiu", "full_cns", "eon_bridge"):
            text = (ROOT / "core" / "brain" / "backends" / name / "README.md").read_text(encoding="utf-8")
            self.assertIn(caveats, text, f"caveat block mismatch in {name}")

    def test_no_document_calls_output_an_upload(self):
        docs = [ROOT / "README.md", ROOT / "core" / "brain" / "README.md"]
        docs += sorted((ROOT / "core" / "brain" / "backends").rglob("README.md"))
        for path in docs:
            for line in path.read_text(encoding="utf-8").splitlines():
                low = line.lower()
                if "upload" in low:
                    self.assertIn("not a mind upload", low, f"unnegated upload claim in {path}: {line}")


if __name__ == "__main__":
    unittest.main()
