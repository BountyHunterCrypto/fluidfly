# SPDX-License-Identifier: Apache-2.0
"""Unit tests for the deterministic CSR compiler using a tiny CSV fixture."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data import compile as compile_module  # noqa: E402
from data.compile import main as compile_main  # noqa: E402

CSV = """pre,post,weight
0,1,2
0,1,3
1,2,-4
2,0,1
3,3,5
0,5,1
"""

NEURONS = """,Completed
1000,True
1001,True
1002,True
1003,True
"""


def read_array(path: Path, typecode: str) -> list:
    arr = array(typecode)
    arr.frombytes(path.read_bytes())
    if sys.byteorder != "little":
        arr.byteswap()
    return arr.tolist()


class CompileTests(unittest.TestCase):
    def _run(self, tmp: Path, out: Path) -> int:
        csv_path = tmp / "edges.csv"
        neurons_path = tmp / "neurons.csv"
        csv_path.write_text(CSV, encoding="utf-8")
        neurons_path.write_text(NEURONS, encoding="utf-8")
        return compile_main(
            [
                "--input",
                str(csv_path),
                "--neurons",
                str(neurons_path),
                "--input-format",
                "csv",
                "--subset",
                "4",
                "--shard-size",
                "4",
                "--target-fan-in-sum",
                "1.0",
                "--allow-low-ratio",
                "--out",
                str(out),
            ]
        )

    def test_csr_is_fan_in_normalized_and_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            out_a = tmp / "a"
            out_b = tmp / "b"
            self.assertEqual(self._run(tmp, out_a), 0)
            self.assertEqual(self._run(tmp, out_b), 0)

            art_a = (out_a / "artifact.json").read_bytes()
            art_b = (out_b / "artifact.json").read_bytes()
            self.assertEqual(art_a, art_b)
            artifact = json.loads(art_a)
            self.assertEqual(artifact["total_neurons"], 4)
            self.assertEqual(artifact["total_nnz"], 4)
            self.assertGreater(artifact["ratio"], 0)
            self.assertIn("FlyWire", artifact["attribution"])
            self.assertIn("CC BY 4.0", artifact["attribution"])
            shard_meta = json.loads((out_a / "shard_00000" / "meta.json").read_text(encoding="utf-8"))
            self.assertEqual(shard_meta["attribution"], artifact["attribution"])

            shard = out_a / "shard_00000"
            indptr = read_array(shard / "csr_indptr.bin", "i")
            indices = read_array(shard / "csr_indices.bin", "i")
            data = read_array(shard / "csr_data.bin", "f")
            ids = read_array(shard / "neuron_ids.bin", "q")
            self.assertEqual(indptr, [0, 1, 2, 3, 4])
            self.assertEqual(indices, [2, 0, 1, 3])
            self.assertEqual(ids, [1000, 1001, 1002, 1003])
            # Duplicate 0->1 edges (2 + 3) normalize to 1.0 for postsynaptic 1.
            for post in range(4):
                start, end = indptr[post], indptr[post + 1]
                total = sum(abs(v) for v in data[start:end])
                self.assertAlmostEqual(total, 1.0, places=5)
            self.assertAlmostEqual(data[1], 1.0, places=5)  # post 1 <- pre 0
            self.assertAlmostEqual(data[2], -1.0, places=5)  # post 2 <- pre 1

            for name in ("neuron_ids.bin", "csr_indptr.bin", "csr_indices.bin", "csr_data.bin"):
                self.assertEqual((out_a / "shard_00000" / name).read_bytes(), (out_b / "shard_00000" / name).read_bytes())

    def test_resume_reuses_valid_shard_without_re_streaming(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            csv_path = tmp / "edges.csv"
            neurons_path = tmp / "neurons.csv"
            csv_path.write_text(CSV, encoding="utf-8")
            neurons_path.write_text(NEURONS, encoding="utf-8")
            base = [
                "--input", str(csv_path), "--neurons", str(neurons_path),
                "--input-format", "csv", "--subset", "4", "--shard-size", "2",
                "--target-fan-in-sum", "1.0", "--allow-low-ratio",
            ]
            fresh = tmp / "fresh"
            resumed = tmp / "resumed"
            self.assertEqual(compile_main(base + ["--out", str(fresh)]), 0)
            # Simulate an interrupted run: only shard 0 completed.
            self.assertEqual(compile_main([
                "--input", str(csv_path), "--neurons", str(neurons_path),
                "--input-format", "csv", "--subset", "2", "--shard-size", "2",
                "--target-fan-in-sum", "1.0", "--allow-low-ratio", "--out", str(resumed),
            ]), 0)
            calls = []
            original = compile_module.iter_edges_csv

            def spy(path, start, count):
                calls.append((start, count))
                return original(path, start, count)

            compile_module.iter_edges_csv = spy
            try:
                rc = compile_main(base + ["--resume", "--out", str(resumed)])
            finally:
                compile_module.iter_edges_csv = original
            self.assertEqual(rc, 0)
            self.assertEqual(calls, [(2, 2)])  # shard 0 reused, only shard 1 streamed
            self.assertEqual((fresh / "artifact.json").read_bytes(),
                             (resumed / "artifact.json").read_bytes())
            for name in ("csr_data.bin", "csr_indices.bin", "csr_indptr.bin", "neuron_ids.bin"):
                self.assertEqual((fresh / "shard_00000" / name).read_bytes(),
                                 (resumed / "shard_00000" / name).read_bytes())

    def test_arrow_malecns_and_banc_adapters(self) -> None:
        try:
            import pyarrow as pa
            import pyarrow.feather as feather
        except ModuleNotFoundError:
            self.skipTest("pyarrow not installed")
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            # MaleCNS v1.0 fixture: body_pre, body_post, weight; ids from bodyId.
            feather.write_feather(pa.table({
                "bodyId": [400, 100, 300, 200],
                "type": ["a", "b", "c", "d"],
            }), tmp / "manc_annotations.feather")
            feather.write_feather(pa.table({
                "body_pre": [100, 100, 200, 400, 999],
                "body_post": [200, 200, 300, 100, 100],
                "weight": [2, 3, -4, 5, 7],
            }), tmp / "manc_weights.feather")
            out = tmp / "manc_out"
            rc = compile_main([
                "--input", str(tmp / "manc_weights.feather"),
                "--neurons", str(tmp / "manc_annotations.feather"),
                "--input-format", "arrow-malecns", "--subset", "4", "--shard-size", "4",
                "--target-fan-in-sum", "1.0", "--allow-low-ratio", "--out", str(out),
            ])
            self.assertEqual(rc, 0)
            artifact = json.loads((out / "artifact.json").read_text(encoding="utf-8"))
            self.assertEqual(artifact["total_neurons"], 4)
            self.assertEqual(artifact["total_nnz"], 3)
            self.assertIn("MaleCNS", artifact["attribution"])
            shard = out / "shard_00000"
            indptr = read_array(shard / "csr_indptr.bin", "i")
            indices = read_array(shard / "csr_indices.bin", "i")
            data = read_array(shard / "csr_data.bin", "f")
            ids = read_array(shard / "neuron_ids.bin", "q")
            self.assertEqual(ids, [100, 200, 300, 400])
            self.assertEqual(indptr, [0, 1, 2, 3, 3])
            self.assertEqual(indices, [3, 0, 1])
            for post in range(4):
                start, end = indptr[post], indptr[post + 1]
                total = sum(abs(v) for v in data[start:end])
                self.assertAlmostEqual(total, 1.0 if end > start else 0.0, places=5)

            # BANC v888 fixture: pre/post digit strings, norm weight; ids from banc_888_id.
            banc_ids = ["720575940000000003", "720575940000000001",
                        "720575940000000004", "720575940000000002"]
            feather.write_feather(pa.table({"banc_888_id": banc_ids}),
                                  tmp / "banc_meta.feather")
            feather.write_feather(pa.table({
                "pre": ["720575940000000001", "720575940000000002", "720575940000000003",
                        "720575940000000004", "720575949999999999"],
                "post": ["720575940000000002", "720575940000000003", "720575940000000001",
                         "720575940000000004", "720575940000000001"],
                "count": [2, 3, 1, 4, 9],
                "norm": [0.5, 0.25, 1.0, 0.75, 9.0],
            }), tmp / "banc_edges.feather")
            out_b = tmp / "banc_out"
            rc = compile_main([
                "--input", str(tmp / "banc_edges.feather"),
                "--neurons", str(tmp / "banc_meta.feather"),
                "--input-format", "arrow-banc", "--subset", "4", "--shard-size", "4",
                "--target-fan-in-sum", "1.0", "--allow-low-ratio", "--out", str(out_b),
            ])
            self.assertEqual(rc, 0)
            artifact_b = json.loads((out_b / "artifact.json").read_text(encoding="utf-8"))
            self.assertEqual(artifact_b["total_neurons"], 4)
            self.assertEqual(artifact_b["total_nnz"], 4)
            self.assertIn("BANC", artifact_b["attribution"])
            shard_b = out_b / "shard_00000"
            ids_b = read_array(shard_b / "neuron_ids.bin", "q")
            self.assertEqual(ids_b, sorted(int(x) for x in banc_ids))
            indptr_b = read_array(shard_b / "csr_indptr.bin", "i")
            for post in range(4):
                start, end = indptr_b[post], indptr_b[post + 1]
                self.assertEqual(end - start, 1)
                total = sum(abs(v) for v in read_array(shard_b / "csr_data.bin", "f")[start:end])
                self.assertAlmostEqual(total, 1.0, places=5)

    def test_commercial_flag_refuses_noncommercial_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_name:
            tmp = Path(tmp_name)
            csv_path = tmp / "edges.csv"
            neurons_path = tmp / "neurons.csv"
            csv_path.write_text(CSV, encoding="utf-8")
            neurons_path.write_text(NEURONS, encoding="utf-8")
            good_manifest = tmp / "good.yaml"
            good_manifest.write_text((ROOT / "data" / "manifest.yaml").read_text(encoding="utf-8"), encoding="utf-8")
            base = [
                "--input", str(csv_path), "--neurons", str(neurons_path),
                "--input-format", "csv", "--subset", "4", "--shard-size", "4",
                "--allow-low-ratio", "--commercial",
            ]
            rc = compile_main(base + ["--manifest", str(good_manifest), "--out", str(tmp / "ok")])
            self.assertEqual(rc, 0)
            self.assertTrue(json.loads((tmp / "ok" / "artifact.json").read_text(encoding="utf-8"))["commercial_build"])
            nc_manifest = tmp / "nc.yaml"
            text = good_manifest.read_text(encoding="utf-8").replace("CC-BY-4.0", "CC-BY-NC-4.0", 1)
            nc_manifest.write_text(text, encoding="utf-8")
            rc = compile_main(base + ["--manifest", str(nc_manifest), "--out", str(tmp / "bad")])
            self.assertEqual(rc, 2)
            self.assertFalse((tmp / "bad" / "artifact.json").exists())


if __name__ == "__main__":
    unittest.main()
