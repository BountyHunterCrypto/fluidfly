# SPDX-License-Identifier: Apache-2.0
"""Gate 4 input tape and replay tests (D3)."""
from __future__ import annotations

import dataclasses
import tempfile
import unittest
from pathlib import Path

from core.config import load_config
from core.record import InputTape, TapeError
from core.sim import Engine

ROOT = Path(__file__).resolve().parent.parent
PARAMS = ROOT / "params" / "fluidfly-1.0.json"


def small_cfg(n=4, ticks=40, scalar=False):
    base = load_config(PARAMS)
    cfg = dataclasses.replace(
        base,
        grid=dataclasses.replace(base.grid, nx=n, ny=n, nz=n),
        time=dataclasses.replace(base.time, max_ticks=ticks),
    )
    if scalar:
        cfg = dataclasses.replace(
            cfg,
            scalar=dataclasses.replace(base.scalar, enabled=True, source_cell=0, sink_cell=1,
                                       deposit_every=10, deposit_amount=0.5,
                                       delivery_threshold=0.001, decay_per_tick=0.0),
        )
    return cfg


class TapeTests(unittest.TestCase):
    def test_canonical_roundtrip_and_ordering(self):
        tape = InputTape()
        tape.append(5, "inject_force", {"fx": 0.001, "fy": 0.0, "fz": 0.0})
        tape.append(10, "set_tau", {"tau": 0.7})
        tape.append(10, "ramp_tau", {"delta": 0.1})
        blob = tape.to_bytes()
        self.assertEqual(blob, InputTape.from_bytes(blob).to_bytes())
        self.assertEqual(tape.sha256_hex(), InputTape.from_bytes(blob).sha256_hex())
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "tape.jsonl"
            tape.write(path)
            self.assertEqual(path.read_bytes(), blob)
            loaded = InputTape.from_file(path)
            self.assertEqual(len(loaded), 3)
            self.assertEqual(loaded.entries_for_tick(5)[0].kind, "inject_force")
            self.assertEqual(len(loaded.entries_for_tick(10)), 2)
            self.assertEqual(loaded.entries_for_tick(11), [])
        with self.assertRaises(TapeError):
            tape.append(4, "set_tau", {"tau": 0.7})
        with self.assertRaises(TapeError):
            tape.append(1, "set_tau", {"tau": float("nan")})
        with self.assertRaises(TapeError):
            InputTape.from_bytes(b'{"data":{},"kind":"x","seq":1,"tick":0}\n')
        missed = InputTape()
        missed.append(3, "set_tau", {"tau": 0.7})
        with self.assertRaises(TapeError):
            missed.entries_for_tick(4)


class ReplayTests(unittest.TestCase):
    def test_tape_replay_reproduces_event_log_byte_for_byte(self):
        cfg = small_cfg()
        recorded = Engine(cfg, record_inputs=True)
        for i in range(1, 41):
            if i == 5:
                recorded.queue_input("inject_force", {"fx": 0.001, "fy": 0.0, "fz": 0.0})
            elif i == 10:
                recorded.queue_input("set_tau", {"tau": 0.7})
            elif i == 15:
                recorded.queue_input("ramp_tau", {"delta": 0.1})
            elif i == 20:
                recorded.queue_input("inject_force", {"fx": 0.0, "fy": 0.0, "fz": 0.0})
            recorded.step()
        tape = recorded.tape
        self.assertIsNotNone(tape)
        self.assertEqual([e.tick for e in tape.entries], [5, 10, 15, 20])
        self.assertGreater(recorded.field.max_speed_lattice, 0.0)
        input_events = [ev for ev in recorded.events if ev.kind == "input"]
        self.assertEqual(len(input_events), 4)

        reloaded_tape = InputTape.from_bytes(tape.to_bytes())
        replay = Engine(cfg, tape=reloaded_tape)
        replay.run(40)
        self.assertEqual(replay.events.to_bytes(), recorded.events.to_bytes())
        self.assertEqual(replay.log_hash(), recorded.log_hash())
        self.assertEqual(replay.state_hash(), recorded.state_hash())
        self.assertEqual(replay.state_dict(), recorded.state_dict())

    def test_replay_with_scalar_deposit(self):
        cfg = small_cfg(ticks=20, scalar=True)
        recorded = Engine(cfg, record_inputs=True)
        for i in range(1, 21):
            if i == 3:
                recorded.queue_input("deposit_scalar", {"cell": 0, "amount": 2.0})
            recorded.step()
        replay = Engine(cfg, tape=InputTape.from_bytes(recorded.tape.to_bytes()))
        replay.run(20)
        self.assertEqual(replay.events.to_bytes(), recorded.events.to_bytes())
        self.assertEqual(replay.state_hash(), recorded.state_hash())
        self.assertAlmostEqual(replay.scalar.mass(), recorded.scalar.mass(), delta=1e-12)

    def test_input_validation_and_replay_guard(self):
        cfg = small_cfg(ticks=5)
        eng = Engine(cfg, record_inputs=True)
        with self.assertRaises(TapeError):
            eng.queue_input("unknown", {})
        with self.assertRaises(TapeError):
            eng.queue_input("set_tau", {"tau": 0.7, "extra": 1})
        with self.assertRaises(TapeError):
            eng.queue_input("inject_force", {"fx": 1.0, "fy": 0.0})
        with self.assertRaises(TapeError):
            eng.queue_input("deposit_scalar", {"cell": 0, "amount": 1.0})  # scalar disabled
        tape = InputTape()
        replay = Engine(cfg, tape=tape)
        with self.assertRaises(TapeError):
            replay.queue_input("set_tau", {"tau": 0.7})
        with self.assertRaises(ValueError):
            Engine(cfg, tape=tape, record_inputs=True)


if __name__ == "__main__":
    unittest.main()
