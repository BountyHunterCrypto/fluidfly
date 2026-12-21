# SPDX-License-Identifier: Apache-2.0
"""Content-addressed, versioned snapshots with forward migration (Gate 4, D5-D7).

Snapshot format history
-----------------------
- v0: legacy raw engine state mapping (no envelope, no recorded state hash).
- v1: envelope ``{"format_version": 1, "state": {...}}``.
- v2 (current): adds ``state_hash`` (SHA-256 of canonical state JSON) and
  ``hash_algorithm: "sha256"``. Content address = SHA-256 of canonical v2
  wrapper bytes; file name is ``<address>.json``.

Loading a v0 or v1 snapshot migrates it forward and returns the recorded diff
steps. Loading verifies the recorded state hash after restore (D6).
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .attribution import ATTRIBUTION_TEXT

__all__ = [
    "SNAPSHOT_FORMAT_VERSION",
    "SnapshotError",
    "canonical_json_bytes",
    "state_sha256",
    "migrate_snapshot",
    "make_snapshot",
    "SnapshotStore",
]

SNAPSHOT_FORMAT_VERSION = 2


class SnapshotError(RuntimeError):
    """Typed snapshot format, hash, or migration error."""


def canonical_json_bytes(obj: Any) -> bytes:
    """Canonical JSON: sorted keys, compact separators, ASCII, no NaN/Inf."""
    try:
        return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise SnapshotError(f"state is not canonical-JSON serializable: {exc}") from exc


def state_sha256(state: Dict[str, Any]) -> str:
    """SHA-256 of the canonical state mapping."""
    return hashlib.sha256(canonical_json_bytes(state)).hexdigest()


def migrate_snapshot(wrapper: Any) -> Tuple[Dict[str, Any], List[str]]:
    """Migrate a snapshot wrapper forward to the current format.

    Returns ``(migrated_wrapper, diff_steps)``. Future versions and malformed
    envelopes raise :class:`SnapshotError`.
    """
    if not isinstance(wrapper, dict):
        raise SnapshotError("snapshot must be a JSON object")
    data = copy.deepcopy(wrapper)
    steps: List[str] = []
    version = data.get("format_version", 0)
    if not isinstance(version, int) or isinstance(version, bool) or version < 0:
        raise SnapshotError("snapshot format_version must be a non-negative integer")
    if version > SNAPSHOT_FORMAT_VERSION:
        raise SnapshotError(f"unsupported future snapshot format_version {version}")

    if version == 0:
        # Legacy raw state mapping: fields tick/tau/field/streams at top level.
        if "state" in data and "tick" not in data:
            state = data["state"]
        else:
            state = data
        if not isinstance(state, dict):
            raise SnapshotError("legacy snapshot state must be an object")
        data = {"format_version": 1, "state": state}
        steps.append("v0->v1: wrapped raw engine state in versioned snapshot envelope")
        version = 1

    if version == 1:
        state = data.get("state")
        if not isinstance(state, dict):
            raise SnapshotError("snapshot v1 requires a state object")
        data["state_hash"] = state_sha256(state)
        data["hash_algorithm"] = "sha256"
        data["attribution"] = ATTRIBUTION_TEXT
        data["format_version"] = 2
        steps.append("v1->v2: added state_hash, hash_algorithm, and attribution fields")
        version = 2

    if version == 2:
        if not isinstance(data.get("state"), dict):
            raise SnapshotError("snapshot v2 requires a state object")
        expected = state_sha256(data["state"])
        if data.get("hash_algorithm") != "sha256":
            raise SnapshotError("snapshot v2 requires hash_algorithm='sha256'")
        if data.get("state_hash") != expected:
            raise SnapshotError("snapshot state_hash does not match canonical state")
    return data, steps


def make_snapshot(engine) -> Dict[str, Any]:
    """Build a canonical v2 snapshot wrapper from an engine."""
    state = engine.state_dict()
    return {
        "format_version": SNAPSHOT_FORMAT_VERSION,
        "hash_algorithm": "sha256",
        "attribution": ATTRIBUTION_TEXT,
        "state_hash": state_sha256(state),
        "state": state,
    }


class SnapshotStore:
    """Content-addressed snapshot directory (``<sha256>.json`` files)."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def write(self, engine) -> Dict[str, Any]:
        """Write a snapshot of ``engine`` and return its content address metadata."""
        wrapper = make_snapshot(engine)
        blob = canonical_json_bytes(wrapper)
        address = hashlib.sha256(blob).hexdigest()
        path = self.directory / f"{address}.json"
        if not path.exists():
            path.write_bytes(blob)
        return {"address": address, "path": str(path), "tick": wrapper["state"]["tick"],
                "state_hash": wrapper["state_hash"], "format_version": SNAPSHOT_FORMAT_VERSION}

    def read(self, path_or_address) -> Tuple[Dict[str, Any], List[str], Dict[str, Any]]:
        """Read, migrate, and validate a snapshot; returns (state, diff, wrapper)."""
        path = Path(path_or_address)
        if not path.exists():
            path = self.directory / f"{path_or_address}.json"
        if not path.exists():
            raise SnapshotError(f"snapshot not found: {path_or_address}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SnapshotError(f"cannot read snapshot {path}: {exc}") from exc
        wrapper, diff = migrate_snapshot(raw)
        # Content-addressing check for v2 files written by this store.
        blob = canonical_json_bytes(wrapper)
        address = hashlib.sha256(blob).hexdigest()
        if path.stem != address and raw.get("format_version", 0) == SNAPSHOT_FORMAT_VERSION:
            raise SnapshotError(f"snapshot content address mismatch: file stem {path.stem} != {address}")
        return wrapper["state"], diff, wrapper

    def load_into(self, engine, path_or_address) -> List[str]:
        """Restore a snapshot into ``engine`` and verify the reloaded state hash."""
        state, diff, wrapper = self.read(path_or_address)
        engine.restore_state_dict(state)
        actual = engine.state_hash()
        if actual != wrapper["state_hash"]:
            raise SnapshotError(f"reloaded state hash {actual} != recorded {wrapper['state_hash']}")
        return diff
