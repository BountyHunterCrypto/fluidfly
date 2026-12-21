#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Gate 4 demo: record a tape, replay byte-identically, snapshot and reload."""
from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.config import load_config  # noqa: E402
from core.record import InputTape, SnapshotStore  # noqa: E402
from core.sim import Engine  # noqa: E402


def main() -> int:
    base = load_config(ROOT / "params" / "fluidfly-1.0.json")
    cfg = dataclasses.replace(
        base,
        grid=dataclasses.replace(base.grid, nx=4, ny=4, nz=4),
        time=dataclasses.replace(base.time, max_ticks=60),
    )
    recorded = Engine(cfg, record_inputs=True)
    for i in range(1, 61):
        if i == 10:
            recorded.queue_input("inject_force", {"fx": 0.001, "fy": 0.0, "fz": 0.0})
        elif i == 25:
            recorded.queue_input("set_tau", {"tau": 0.7})
        elif i == 40:
            recorded.queue_input("ramp_tau", {"delta": 0.05})
        recorded.step()

    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    tape_path = artifacts / "gate4_tape.jsonl"
    recorded.tape.write(tape_path)
    replay = Engine(cfg, tape=InputTape.from_file(tape_path))
    replay.run(60)
    replay_ok = (replay.events.to_bytes() == recorded.events.to_bytes()
                 and replay.state_hash() == recorded.state_hash())

    store = SnapshotStore(artifacts / "gate4_snapshots")
    ref = store.write(recorded)
    restored = Engine(cfg)
    store.load_into(restored, ref["address"])
    reload_ok = restored.state_hash() == recorded.state_hash()

    # Exact continuation: both advance 10 more ticks and must stay identical.
    recorded.run(10)
    restored.run(10)
    continuation_ok = recorded.state_hash() == restored.state_hash()

    print("FLUIDFLY Gate 4 demo")
    print(f"  tape entries:      {len(recorded.tape)}")
    print(f"  tape sha256:       {recorded.tape.sha256_hex()}")
    print(f"  event log sha256:  {recorded.log_hash()}")
    print(f"  snapshot address:  {ref['address']}")
    print(f"  snapshot sha256:   {ref['state_hash']}")
    print(f"  replay identical:  {replay_ok}")
    print(f"  reload hash match: {reload_ok}")
    print(f"  continuation match:{continuation_ok}")
    if not (replay_ok and reload_ok and continuation_ok):
        print("GATE 4 FAILED", file=sys.stderr)
        return 1
    print("GATE 4 OK: tape replay and snapshots verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
