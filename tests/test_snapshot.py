# SPDX-License-Identifier: Apache-2.0
"""Gate 4 snapshot tests (D5-D7): content addressing, reload hash, migration."""
from __future__ import annotations

import dataclasses
import json
import tempfile
import unittest
from pathlib import Path

from core.config import load_config
from core.record import (
    SNAPSHOT_FORMAT_VERSION,
    SnapshotError,
    SnapshotStore,
    canonical_json_bytes,
    migrate_snapshot,
    state_sha256,
)
from core.sim import Engine

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


def closed_cfg(n=4, ticks=40):
    base = load_config(PARAMS)
    return dataclasses.replace(
        base,
        grid=dataclasses.replace(base.grid, nx=n, ny=n, nz=n),
        time=dataclasses.replace(base.time, max_ticks=ticks),
        agents=dataclasses.replace(base.agents, enabled=True, count=4),
        brain=dataclasses.replace(base.brain, enabled=True, backend="surrogate",
                                  n_neurons=16, kc_cells=16, kc_k=4),
        coupling=dataclasses.replace(base.coupling, enabled=True, bridge="linear",
                                     force_scale=0.0001, max_force=0.00025),
        scalar=dataclasses.replace(base.scalar, enabled=True, source_cell=0, sink_cell=1,
                                   deposit_every=1, deposit_amount=1.0,
                                   delivery_threshold=0.001, decay_per_tick=0.0),
    )


class SnapshotTests(unittest.TestCase):
    def test_content_addressed_write_reload_and_continuation(self):
        cfg = closed_cfg()
        eng = Engine(cfg)
        eng.run(15)
        with tempfile.TemporaryDirectory() as td:
            store = SnapshotStore(td)
            ref = store.write(eng)
            self.assertEqual(ref["format_version"], SNAPSHOT_FORMAT_VERSION)
            path = Path(ref["path"])
            self.assertEqual(path.name, ref["address"] + ".json")
            blob = path.read_bytes()
            self.assertNotIn(b"timestamp", blob)
            self.assertIn(b"attribution", blob)
            # Content-addressed: writing the same state twice yields the same file.
            ref2 = store.write(eng)
            self.assertEqual(ref["address"], ref2["address"])
            self.assertEqual(len(list(Path(td).glob("*.json"))), 1)

            restored = Engine(cfg)
            diff = store.load_into(restored, ref["address"])
            self.assertEqual(diff, [])
            self.assertEqual(restored.state_hash(), eng.state_hash())
            self.assertEqual(restored.state_dict(), eng.state_dict())
            self.assertEqual(restored.tick, 15)

            # Continuing both engines produces identical state (exact snapshot).
            eng.run(10)
            restored.run(10)
            self.assertEqual(restored.state_hash(), eng.state_hash())
            self.assertEqual(restored.state_dict(), eng.state_dict())

    def test_v0_and_v1_migration_recorded_diff(self):
        cfg = load_config(PARAMS)
        cfg = dataclasses.replace(cfg, grid=dataclasses.replace(cfg.grid, nx=4, ny=4, nz=4),
                                  time=dataclasses.replace(cfg.time, max_ticks=20))
        eng = Engine(cfg)
        eng.run(10)
        state = eng.state_dict()
        with tempfile.TemporaryDirectory() as td:
            store = SnapshotStore(td)
            v0_path = Path(td) / "legacy_v0.json"
            v0_path.write_text(json.dumps(state, sort_keys=True), encoding="utf-8")
            migrated_state, diff, wrapper = store.read(v0_path)
            self.assertEqual(len(diff), 2)
            self.assertIn("v0->v1", diff[0])
            self.assertIn("v1->v2", diff[1])
            self.assertEqual(wrapper["format_version"], SNAPSHOT_FORMAT_VERSION)
            self.assertEqual(wrapper["state_hash"], state_sha256(state))
            target = Engine(cfg)
            store.load_into(target, v0_path)
            self.assertEqual(target.state_hash(), eng.state_hash())

            v1_path = Path(td) / "legacy_v1.json"
            v1_path.write_text(json.dumps({"format_version": 1, "state": state}, sort_keys=True),
                               encoding="utf-8")
            _, diff1, wrapper1 = store.read(v1_path)
            self.assertEqual(len(diff1), 1)
            self.assertIn("v1->v2", diff1[0])
            self.assertEqual(wrapper1["state_hash"], state_sha256(state))

    def test_tamper_and_future_version_rejected(self):
        cfg = load_config(PARAMS)
        cfg = dataclasses.replace(cfg, grid=dataclasses.replace(cfg.grid, nx=4, ny=4, nz=4),
                                  time=dataclasses.replace(cfg.time, max_ticks=10))
        eng = Engine(cfg)
        eng.run(3)
        with tempfile.TemporaryDirectory() as td:
            store = SnapshotStore(td)
            ref = store.write(eng)
            path = Path(ref["path"])
            raw = json.loads(path.read_text(encoding="utf-8"))
            raw["state"]["tick"] = 999
            tampered = Path(td) / "tampered.json"
            tampered.write_text(json.dumps(raw), encoding="utf-8")
            with self.assertRaises(SnapshotError):
                store.read(tampered)
            # Wrong content address for a v2 file is rejected.
            wrong = Path(td) / ("0" * 64 + ".json")
            wrong.write_bytes(path.read_bytes())
            with self.assertRaises(SnapshotError):
                store.read(wrong)
            with self.assertRaises(SnapshotError):
                migrate_snapshot({"format_version": SNAPSHOT_FORMAT_VERSION + 1, "state": {}})
            with self.assertRaises(SnapshotError):
                migrate_snapshot([])
            with self.assertRaises(SnapshotError):
                store.read(Path(td) / "missing.json")

    def test_canonical_json_is_deterministic(self):
        a = canonical_json_bytes({"b": 1, "a": [2, 3]})
        b = canonical_json_bytes({"a": [2, 3], "b": 1})
        self.assertEqual(a, b)
        self.assertEqual(a, b'{"a":[2,3],"b":1}')
        with self.assertRaises(SnapshotError):
            canonical_json_bytes({"x": float("nan")})


if __name__ == "__main__":
    unittest.main()
