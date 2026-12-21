# SPDX-License-Identifier: Apache-2.0
"""Unit tests for verified fetch behavior (local files only, no network)."""
from __future__ import annotations

import hashlib
import logging
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from data.fetch import (  # noqa: E402
    HashMismatchError,
    fetch_entry,
    sha256_file,
    verify_remote,
)
from data.fetch import main as fetch_main  # noqa: E402

LOGGER = logging.getLogger("fluidfly.tests.fetch")
LOGGER.addHandler(logging.NullHandler())


def make_entry(path: Path, data: bytes) -> dict:
    return {
        "id": "test_file",
        "url": path.resolve().as_uri(),
        "license": "CC0-1.0",
        "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data),
        "minconf": 0.0,
        "consumers": ["test"],
        "tier": "stream",
        "profiles": ["test"],
        "subdir": "sub",
        "filename": "file.bin",
    }


class FetchTests(unittest.TestCase):
    def test_cached_file_is_verified_and_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = b"fluidfly test payload"
            source = tmp_path / "source.bin"
            source.write_bytes(data)
            entry = make_entry(source, data)
            dest = tmp_path / "dest"
            target = dest / "sub" / "file.bin"
            target.parent.mkdir(parents=True)
            target.write_bytes(data)
            result = fetch_entry(entry, dest, logger=LOGGER)
            self.assertEqual(result.status, "cached")
            self.assertEqual(result.sha256, entry["sha256"])

    def test_existing_mismatch_is_typed_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = b"expected bytes"
            source = tmp_path / "source.bin"
            source.write_bytes(data)
            entry = make_entry(source, data)
            dest = tmp_path / "dest"
            target = dest / "sub" / "file.bin"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"wrong bytes")
            with self.assertRaises(HashMismatchError):
                fetch_entry(entry, dest, logger=LOGGER)

    def test_force_replaces_mismatched_file_from_local_uri(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = b"fresh bytes"
            source = tmp_path / "source.bin"
            source.write_bytes(data)
            entry = make_entry(source, data)
            dest = tmp_path / "dest"
            target = dest / "sub" / "file.bin"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"stale")
            result = fetch_entry(entry, dest, force=True, logger=LOGGER)
            self.assertEqual(result.status, "downloaded")
            self.assertEqual(target.read_bytes(), data)
            self.assertEqual(sha256_file(target), entry["sha256"])

    def test_hash_only_streams_without_writing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = b"stream me"
            source = tmp_path / "source.bin"
            source.write_bytes(data)
            entry = make_entry(source, data)
            result = verify_remote(entry, LOGGER)
            self.assertEqual(result.status, "verified")
            self.assertEqual(result.size_bytes, len(data))
            self.assertIsNone(result.path)

    def _write_manifest(self, path: Path, url: str, sha256: str, size: int) -> None:
        path.write_text(
            "version: 1\n"
            'generated: "2026-12-21"\n'
            "files:\n"
            "  - id: t\n"
            f'    url: "{url}"\n'
            '    license: "CC0-1.0"\n'
            '    retrieved: "2026-12-21"\n'
            f'    sha256: "{sha256}"\n'
            f"    size_bytes: {size}\n"
            "    minconf: 0.0\n"
            "    consumers: [test]\n"
            "    tier: stream\n"
            "    profiles: [test]\n"
            "    subdir: test\n"
            "    filename: file.bin\n"
            "repos: []\n",
            encoding="utf-8",
        )

    def test_cli_exit_codes_distinguish_drift_from_transport(self) -> None:
        # verify.yml opens a drift issue only for exit 2 (integrity), never exit 3 (transport).
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = b"actual bytes"
            source = tmp_path / "source.bin"
            source.write_bytes(data)
            drift = tmp_path / "drift.yaml"
            self._write_manifest(drift, source.resolve().as_uri(), "0" * 64, len(data))
            rc = fetch_main(["--manifest", str(drift), "--id", "t", "--hash-only", "--quiet"])
            self.assertEqual(rc, 2)
            transport = tmp_path / "transport.yaml"
            missing = (tmp_path / "missing.bin").resolve().as_uri()
            self._write_manifest(transport, missing, "0" * 64, len(data))
            rc = fetch_main(["--manifest", str(transport), "--id", "t", "--hash-only", "--quiet"])
            self.assertEqual(rc, 3)

    def test_hash_only_detects_wrong_manifest_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            data = b"actual"
            source = tmp_path / "source.bin"
            source.write_bytes(data)
            entry = make_entry(source, data)
            entry["sha256"] = "0" * 64
            with self.assertRaises(HashMismatchError):
                verify_remote(entry, LOGGER)


if __name__ == "__main__":
    unittest.main()
