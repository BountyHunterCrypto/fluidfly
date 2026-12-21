#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cross-platform FLUIDFLY core-bundle puller.

Works on Windows, macOS, and Linux with Python 3.9+ and the standard library.
Every download is verified against data/manifest.yaml before use. Repos are
cloned with git when available, otherwise fetched as GitHub tarballs.

Usage:
    python scripts/pull_core_bundle.py --profile core
    python scripts/pull_core_bundle.py --profile minimal
    python scripts/pull_core_bundle.py --profile full --dest bundle-full
    python scripts/pull_core_bundle.py --profile repos
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data.fetch import (  # noqa: E402
    DownloadError,
    FetchError,
    HashMismatchError,
    SizeMismatchError,
    fetch_entry,
)
from data.manifest import (  # noqa: E402
    ManifestError,
    load_manifest,
    manifest_sha256,
    select_entries,
)

USER_AGENT = "fluidfly-bundle/0.1 (+https://github.com/BountyHunterCrypto/fluidfly)"


def setup_logging(log_dir: Path) -> tuple[logging.Logger, Path]:
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%SZ", time.gmtime())
    log_path = log_dir / f"bundle-pull-{stamp}.log"
    logger = logging.getLogger("fluidfly.bundle")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S")
    fmt.converter = time.gmtime  # type: ignore[assignment]
    for handler in (logging.StreamHandler(sys.stderr), logging.FileHandler(log_path, encoding="utf-8")):
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    return logger, log_path


def dir_size(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


def _git(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(cwd) if cwd else None,
        check=True,
        text=True,
        capture_output=True,
    )


def _extract_tarball(url: str, dest: Path, logger: logging.Logger) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=str(dest.parent), prefix=f".{dest.name}-") as tmp:
        tmp_path = Path(tmp)
        archive = tmp_path / "repo.tar.gz"
        logger.info("  fallback tarball: %s", url)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp, open(archive, "wb") as fh:
            shutil.copyfileobj(resp, fh)
        extract_dir = tmp_path / "extract"
        extract_dir.mkdir()
        with tarfile.open(archive, "r:gz") as tf:
            if hasattr(tarfile, "data_filter"):
                tf.extractall(extract_dir, filter="data")
            else:
                tf.extractall(extract_dir)
        children = [p for p in extract_dir.iterdir() if p.is_dir()]
        if len(children) != 1:
            raise FetchError(f"unexpected tarball layout for {url}: {children}")
        if dest.exists():
            shutil.rmtree(dest)
        shutil.move(str(children[0]), str(dest))


def fetch_repo(
    repo: dict[str, Any],
    dest_root: Path,
    logger: logging.Logger,
    *,
    force: bool = False,
) -> dict[str, Any]:
    dest = dest_root / repo["dest"]
    if dest.exists() and not force:
        commit = None
        if (dest / ".git").exists() and shutil.which("git"):
            try:
                commit = _git(["rev-parse", "--short", "HEAD"], cwd=dest).stdout.strip()
            except subprocess.CalledProcessError:
                commit = None
        logger.info("repo cached %s (%s)", repo["id"], commit or "no git metadata")
        return {"id": repo["id"], "path": str(dest), "status": "cached", "commit": commit, "url": repo["url"]}

    if dest.exists() and force:
        logger.warning("force: removing repo %s", dest)
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    logger.info("repo %s <- %s @ %s", repo["id"], repo["url"], repo["ref"])

    git = shutil.which("git")
    if git:
        try:
            _git(["clone", "--depth", "1", "--branch", repo["ref"], repo["url"], str(dest)])
            commit = _git(["rev-parse", "--short", "HEAD"], cwd=dest).stdout.strip()
            logger.info("OK repo %s (%s)", repo["id"], commit)
            return {"id": repo["id"], "path": str(dest), "status": "cloned", "commit": commit, "url": repo["url"]}
        except subprocess.CalledProcessError as exc:
            logger.warning("git clone failed for %s: %s", repo["id"], (exc.stderr or "").strip()[:300])
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)

    base = repo["url"].removesuffix(".git")
    tar_url = f"{base}/archive/refs/heads/{repo['ref']}.tar.gz"
    _extract_tarball(tar_url, dest, logger)
    logger.info("OK repo %s (tarball)", repo["id"])
    return {"id": repo["id"], "path": str(dest), "status": "tarball", "commit": None, "url": repo["url"]}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Pull the FLUIDFLY core bundle into a local folder.")
    parser.add_argument("--profile", choices=["minimal", "core", "full", "repos"], default="core")
    parser.add_argument("--dest", default=str(REPO_ROOT / "bundle"))
    parser.add_argument("--manifest", default=str(REPO_ROOT / "data" / "manifest.yaml"))
    parser.add_argument("--force", action="store_true", help="replace existing files/repos")
    parser.add_argument("--skip-repos", action="store_true")
    parser.add_argument("--log-dir", default=str(REPO_ROOT / "logs"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dest_root = Path(args.dest).resolve()
    logger, log_path = setup_logging(Path(args.log_dir))
    logger.info("FLUIDFLY bundle pull starting")
    logger.info("profile=%s dest=%s manifest=%s", args.profile, dest_root, args.manifest)
    started = time.time()
    try:
        manifest = load_manifest(args.manifest)
        manifest_hash = manifest_sha256(args.manifest)
        logger.info("manifest sha256=%s", manifest_hash)

        if args.profile == "repos":
            files: list[dict[str, Any]] = []
            repos = select_entries(manifest, profile="repos", kind="repos")
        else:
            files = select_entries(manifest, profile=args.profile, kind="files")
            repos = [] if args.skip_repos else select_entries(manifest, profile=args.profile, kind="repos")

        logger.info("selected %d file(s), %d repo(s)", len(files), len(repos))
        results: list[dict[str, Any]] = []
        total_downloaded = 0
        for entry in files:
            result = fetch_entry(entry, dest_root, force=args.force, logger=logger)
            results.append(
                {
                    "id": result.id,
                    "path": result.path,
                    "status": result.status,
                    "size_bytes": result.size_bytes,
                    "sha256": result.sha256,
                    "url": result.url,
                }
            )
            if result.status == "downloaded":
                total_downloaded += result.size_bytes

        repo_results: list[dict[str, Any]] = []
        for repo in repos:
            repo_results.append(fetch_repo(repo, dest_root, logger, force=args.force))

        dest_root.mkdir(parents=True, exist_ok=True)
        bundle_bytes = dir_size(dest_root)
        free_bytes = shutil.disk_usage(dest_root).free
        summary = {
            "profile": args.profile,
            "manifest": str(Path(args.manifest).resolve()),
            "manifest_sha256": manifest_hash,
            "dest": str(dest_root),
            "files": results,
            "repos": repo_results,
            "downloaded_bytes_this_run": total_downloaded,
            "bundle_bytes": bundle_bytes,
            "free_bytes_after": free_bytes,
            "log": str(log_path),
            "elapsed_seconds": round(time.time() - started, 3),
        }
        (dest_root / "BUNDLE_MANIFEST.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (dest_root / "README.md").write_text(
            "# FLUIDFLY local bundle (not tracked by git)\n\n"
            f"Profile: `{args.profile}`\n\n"
            f"Manifest SHA-256: `{manifest_hash}`\n\n"
            "This directory is generated by `scripts/pull_core_bundle.py` and is ignored by git.\n"
            "Raw source tables are scratch: delete them with `python scripts/clean_local.py`.\n",
            encoding="utf-8",
        )
        logger.info("bundle bytes=%d (%.1f MiB)", bundle_bytes, bundle_bytes / (1 << 20))
        logger.info("downloaded this run=%d (%.1f MiB)", total_downloaded, total_downloaded / (1 << 20))
        logger.info("free bytes after=%d (%.1f GiB)", free_bytes, free_bytes / (1 << 30))
        logger.info("log=%s", log_path)
        logger.info("OK bundle pull complete in %.1fs", time.time() - started)
        return 0
    except ManifestError as exc:
        logger.error("manifest error: %s", exc)
        return 2
    except (HashMismatchError, SizeMismatchError) as exc:
        logger.error("integrity error: %s", exc)
        return 2
    except (DownloadError, FetchError) as exc:
        logger.error("fetch error: %s", exc)
        return 3
    except KeyboardInterrupt:
        logger.error("interrupted; partial files remain for resume")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
