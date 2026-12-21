# SPDX-License-Identifier: Apache-2.0
# Windows wrapper for the cross-platform FLUIDFLY core-bundle puller.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\pull_core_bundle.ps1 --profile core
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Push-Location $root
try {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if (-not $python) { $python = Get-Command python3 -ErrorAction SilentlyContinue }
    if (-not $python) { throw "Python 3.9+ is required. Install it from https://www.python.org/downloads/ and retry." }
    & $python.Source "scripts\pull_core_bundle.py" @args
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
