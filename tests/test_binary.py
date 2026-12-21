# SPDX-License-Identifier: Apache-2.0
"""G0.2: offline zipapp build produces a runnable executable."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.build_binary import build  # noqa: E402


class BinaryTests(unittest.TestCase):
    def test_zipapp_builds_and_runs_offline(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "fluidfly.pyz"
            built = build(out)
            self.assertTrue(built.exists())
            self.assertGreater(built.stat().st_size, 10_000)
            version = subprocess.run([sys.executable, str(built), "version"],
                                     capture_output=True, text=True, timeout=30)
            self.assertEqual(version.returncode, 0, version.stderr)
            self.assertIn("fluidfly 0.6.0", version.stdout)
            demo = subprocess.run([sys.executable, str(built), "demo", "--ticks", "5"],
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(demo.returncode, 0, demo.stderr)
            self.assertIn("FLUIDFLY demo tick=5", demo.stdout)
            self.assertIn("log_sha256=", demo.stdout)


if __name__ == "__main__":
    unittest.main()
