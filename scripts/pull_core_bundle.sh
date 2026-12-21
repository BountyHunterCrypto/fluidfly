#!/usr/bin/env sh
# SPDX-License-Identifier: Apache-2.0
# POSIX wrapper for the cross-platform FLUIDFLY core-bundle puller.
# Usage: sh scripts/pull_core_bundle.sh --profile core
set -eu
ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
cd "$ROOT"
if command -v python3 >/dev/null 2>&1; then
  PY=python3
elif command -v python >/dev/null 2>&1; then
  PY=python
else
  echo "Python 3.9+ is required." >&2
  exit 127
fi
exec "$PY" scripts/pull_core_bundle.py "$@"
