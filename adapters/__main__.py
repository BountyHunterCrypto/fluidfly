# SPDX-License-Identifier: Apache-2.0
"""Launch any adapter from config: python -m adapters <name> [adapter args...]."""
from __future__ import annotations

import runpy
import sys

ADAPTERS = ("headless", "tui", "web", "game", "notebook")


def main(argv: list[str] | None = None) -> int:
    """Dispatch ``python -m adapters <name> ...`` to the selected adapter module."""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print("usage: python -m adapters <" + "|".join(ADAPTERS) + "> [adapter args...]")
        return 0 if args else 2
    name = args[0]
    if name not in ADAPTERS:
        print(f"unknown adapter {name!r}; choose one of {', '.join(ADAPTERS)}", file=sys.stderr)
        return 2
    sys.argv = [f"adapters.{name}", *args[1:]]
    runpy.run_module(f"adapters.{name}", run_name="__main__", alter_sys=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
