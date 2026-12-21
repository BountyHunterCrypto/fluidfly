# SPDX-License-Identifier: Apache-2.0
"""Event log canonicalization and boundary failure tests."""
import json
import tempfile
import unittest
from pathlib import Path

from core.record import EventLog


class EventLogTests(unittest.TestCase):
    def test_canonical_bytes_and_seq(self):
        log = EventLog()
        log.append(0, "run_start", {"b": 2, "a": 1})
        log.append(5, "sample", {"u": 0.5, "mass": 0.0})
        data = log.to_bytes()
        lines = data.decode("utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertTrue(data.endswith(b"\n"))
        first = json.loads(lines[0])
        self.assertEqual(list(first.keys()), ["data", "kind", "seq", "tick"])
        self.assertEqual(first["seq"], 0)
        self.assertEqual(lines[0], '{"data":{"a":1,"b":2},"kind":"run_start","seq":0,"tick":0}')
        self.assertEqual(log.sha256_hex(), __import__("hashlib").sha256(data).hexdigest())

    def test_nonfinite_and_bad_payloads_fail_loud(self):
        log = EventLog()
        with self.assertRaises(ValueError):
            log.append(1, "bad", {"x": float("nan")})
        with self.assertRaises(ValueError):
            log.append(1, "bad", {"x": float("inf")})
        with self.assertRaises(TypeError):
            log.append(1, "bad", {"x": object()})
        with self.assertRaises(ValueError):
            log.append(-1, "bad", {})
        self.assertEqual(len(log), 0)

    def test_write_roundtrip(self):
        log = EventLog()
        log.append(3, "hello", {"k": [1, 2, 3]})
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "events.jsonl"
            log.write(path)
            self.assertEqual(path.read_bytes(), log.to_bytes())


if __name__ == "__main__":
    unittest.main()
