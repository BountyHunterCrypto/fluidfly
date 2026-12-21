# SPDX-License-Identifier: Apache-2.0
"""Single-entry CLI used by the zipapp executable and as a convenience launcher."""
from __future__ import annotations

import json
import sys


def _default_config():
    try:
        import _embedded_params  # type: ignore
        raw = json.loads(_embedded_params.DEFAULT_PARAMS_JSON)
    except ImportError:
        from pathlib import Path
        raw = json.loads((Path(__file__).resolve().parent / "params" / "fluidfly-1.0.json")
                         .read_text(encoding="utf-8"))
    from core.config import migrate, validate_config
    data, _steps = migrate(raw)
    return validate_config(data)


USAGE = """FLUIDFLY executable
usage: fluidfly <command> [args]
  version                 print version
  demo [--ticks N]        deterministic core demo
  headless|tui|web|game|notebook [--config PATH] [adapter args]
"""


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        print(USAGE, end="")
        return 0 if args else 2
    cmd = args[0]
    if cmd in ("version", "--version"):
        print("fluidfly 0.5.0")
        return 0
    if cmd == "demo":
        ticks = 20
        if "--ticks" in args:
            try:
                ticks = int(args[args.index("--ticks") + 1])
            except (ValueError, IndexError):
                print("demo: --ticks requires an integer", file=sys.stderr)
                return 2
        from core.sim import Engine
        cfg = _default_config()
        eng = Engine(cfg)
        eng.run(ticks)
        print(f"FLUIDFLY demo tick={eng.tick} events={len(eng.events)} "
              f"log_sha256={eng.log_hash()} state_sha256={eng.state_hash()}")
        return 0
    if cmd in ("headless", "tui", "web", "game", "notebook"):
        if "--config" not in args:
            print("note: pass --config PATH when running from the zipapp", file=sys.stderr)
        import importlib
        module = importlib.import_module(f"adapters.{cmd}")
        return int(module.main(args[1:]))
    print(f"unknown command {cmd!r}\n{USAGE}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
