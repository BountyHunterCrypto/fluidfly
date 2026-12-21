#!/usr/bin/env sh
# SPDX-License-Identifier: Apache-2.0
# POSIX wrapper for scripts/size.py.
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
if command -v python3 >/dev/null 2>&1; then
  exec python3 "$ROOT/scripts/size.py" "$@"
else
  exec python "$ROOT/scripts/size.py" "$@"
fi
