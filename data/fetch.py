#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verified, resumable, streaming fetch for manifest entries.

Design rules:
  * SHA-256 is verified before a file is accepted.
  * Partial downloads resume with HTTP Range; servers that ignore Range cause
    a clean restart, never a corrupted append.
  * A missing or hash-mismatched file is a typed error, never a silent skip.
  * `--hash-only` / `--verify-all` stream and hash without saving raw data.
"""
from __future__ import annotations

import argparse
import hashlib
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data.manifest import (  # noqa: E402
    ManifestError,
    load_manifest,
    select_entries,
)

USER_AGENT = "fluidfly-fetch/0.1 (+https://github.com/BountyHunterCrypto/fluidfly)"
DEFAULT_MANIFEST = REPO_ROOT / "data" / "manifest.yaml"
RETRYABLE_HTTP = {408, 425, 429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    """Base class for typed fetch failures."""


class HashMismatchError(FetchError):
    """A file's bytes did not match the manifest SHA-256."""


class DownloadError(FetchError):
    """Network or size failure after retries."""


class SizeMismatchError(FetchError):
    """Downloaded byte count did not match the manifest size_bytes."""


@dataclass
class FetchResult:
    id: str
    path: str | None
    status: str
    size_bytes: int
    sha256: str
    url: str


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def _log(logger: logging.Logger, level: int, message: str, *args: Any) -> None:
    logger.log(level, message, *args)


def _stream_url(url: str, logger: logging.Logger, chunk_size: int = 1 << 20,
                retries: int = 3, timeout: int = 120) -> tuple[str, int]:
    """Stream a URL and return (sha256, byte_count), retrying transport failures.

    Integrity mismatches are raised by the caller; this function raises
    ``DownloadError`` after transport retries are exhausted so callers can
    distinguish network failures (exit 3) from hash drift (exit 2).
    """
    last_error: Exception | None = None
    for attempt in range(1, max(1, retries) + 1):
        h = hashlib.sha256()
        total = 0
        last_log = 0
        req = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    h.update(chunk)
                    total += len(chunk)
                    if total - last_log >= 256 * (1 << 20):
                        logger.info("  streamed %.1f MiB", total / (1 << 20))
                        last_log = total
            return h.hexdigest(), total
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code in RETRYABLE_HTTP and attempt < retries:
                delay = min(60, 2 ** (attempt - 1))
                logger.warning("  HTTP %s streaming attempt %d/%d; retrying in %ss", exc.code, attempt, retries, delay)
                time.sleep(delay)
                continue
            raise DownloadError(f"HTTP {exc.code} for {url}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                delay = min(60, 2 ** (attempt - 1))
                logger.warning("  network error %s streaming attempt %d/%d; retrying in %ss", exc, attempt, retries, delay)
                time.sleep(delay)
                continue
            raise DownloadError(f"network failure for {url}: {exc}") from exc
    raise DownloadError(f"stream failed for {url}: {last_error}")


def verify_remote(entry: dict[str, Any], logger: logging.Logger) -> FetchResult:
    """Stream a URL, hash it, and compare with the manifest. Nothing is saved."""
    entry_id = entry["id"]
    logger.info("verify %s <- %s", entry_id, entry["url"])
    digest, size = _stream_url(entry["url"], logger)
    if size != entry["size_bytes"]:
        raise SizeMismatchError(
            f"{entry_id}: upstream size {size} != manifest size {entry['size_bytes']}"
        )
    if digest != entry["sha256"]:
        raise HashMismatchError(
            f"{entry_id}: upstream sha256 {digest} != manifest sha256 {entry['sha256']}"
        )
    logger.info("verify OK %s (%d bytes, %s)", entry_id, size, digest)
    return FetchResult(entry_id, None, "verified", size, digest, entry["url"])


def fetch_entry(
    entry: dict[str, Any],
    dest_root: str | Path,
    *,
    force: bool = False,
    hash_only: bool = False,
    retries: int = 5,
    timeout: int = 120,
    logger: logging.Logger | None = None,
) -> FetchResult:
    """Fetch one manifest file into dest_root/subdir/filename, verifying SHA-256."""
    logger = logger or logging.getLogger("fluidfly.fetch")
    entry_id = entry["id"]
    if hash_only:
        return verify_remote(entry, logger)

    dest_root = Path(dest_root)
    subdir = entry.get("subdir", "")
    final = dest_root / subdir / entry["filename"]
    part = final.with_name(final.name + ".part")

    if force:
        for path in (final, part):
            if path.exists():
                logger.warning("force: removing %s", path)
                path.unlink()

    if final.exists():
        digest = sha256_file(final)
        if digest == entry["sha256"] and final.stat().st_size == entry["size_bytes"]:
            logger.info("cached %s (%d bytes, %s)", entry_id, final.stat().st_size, digest)
            return FetchResult(entry_id, str(final), "cached", final.stat().st_size, digest, entry["url"])
        raise HashMismatchError(
            f"{entry_id}: existing file {final} does not match manifest "
            f"(size={final.stat().st_size}, sha256={digest}). Use --force to replace it."
        )

    final.parent.mkdir(parents=True, exist_ok=True)
    logger.info("fetch %s (%d bytes) -> %s", entry_id, entry["size_bytes"], final)
    logger.info("  url: %s", entry["url"])

    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        offset = part.stat().st_size if part.exists() else 0
        headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
        if offset > 0:
            headers["Range"] = f"bytes={offset}-"
            logger.info("  resume from %d bytes (attempt %d/%d)", offset, attempt, retries)
        try:
            req = urllib.request.Request(entry["url"], headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                if offset > 0 and status != 206:
                    logger.warning("  server ignored Range (status %s); restarting from zero", status)
                    offset = 0
                    mode = "wb"
                else:
                    mode = "ab" if offset > 0 else "wb"
                total = offset
                last_log = offset
                with open(part, mode) as fh:
                    while True:
                        chunk = resp.read(1 << 20)
                        if not chunk:
                            break
                        fh.write(chunk)
                        total += len(chunk)
                        if total - last_log >= 128 * (1 << 20):
                            logger.info("  downloaded %.1f / %.1f MiB", total / (1 << 20), entry["size_bytes"] / (1 << 20))
                            last_log = total
                    fh.flush()
                    os.fsync(fh.fileno())
            last_error = None
            break
        except urllib.error.HTTPError as exc:
            last_error = exc
            if exc.code == 416 and part.exists():
                logger.warning("  server returned 416; treating existing part as complete")
                break
            if exc.code in RETRYABLE_HTTP and attempt < retries:
                delay = min(60, 2 ** (attempt - 1))
                logger.warning("  HTTP %s on attempt %d/%d; retrying in %ss", exc.code, attempt, retries, delay)
                time.sleep(delay)
                continue
            raise DownloadError(f"{entry_id}: HTTP {exc.code} for {entry['url']}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < retries:
                delay = min(60, 2 ** (attempt - 1))
                logger.warning("  network error %s on attempt %d/%d; retrying in %ss", exc, attempt, retries, delay)
                time.sleep(delay)
                continue
            raise DownloadError(f"{entry_id}: network failure for {entry['url']}: {exc}") from exc

    if last_error is not None and not part.exists():
        raise DownloadError(f"{entry_id}: download failed: {last_error}")

    if not part.exists():
        raise DownloadError(f"{entry_id}: no partial file was produced")

    size = part.stat().st_size
    if size != entry["size_bytes"]:
        raise SizeMismatchError(
            f"{entry_id}: downloaded {size} bytes, manifest expects {entry['size_bytes']}"
        )

    digest = sha256_file(part)
    if digest != entry["sha256"]:
        part.unlink(missing_ok=True)
        raise HashMismatchError(
            f"{entry_id}: sha256 {digest} != manifest {entry['sha256']}; partial file removed"
        )

    os.replace(part, final)
    logger.info("OK %s (%d bytes, %s)", entry_id, size, digest)
    return FetchResult(entry_id, str(final), "downloaded", size, digest, entry["url"])


def _setup_logging(log_path: str | None, quiet: bool) -> logging.Logger:
    logger = logging.getLogger("fluidfly.fetch")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)sZ %(levelname)s %(message)s", "%Y-%m-%dT%H:%M:%S")
    fmt.converter = time.gmtime  # type: ignore[assignment]
    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(fmt)
    if not quiet:
        logger.addHandler(console)
    if log_path:
        path = Path(log_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    return logger


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Verified resumable fetch for FLUIDFLY manifest entries.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--profile", help="manifest profile, e.g. minimal|core|full|all")
    parser.add_argument("--id", action="append", dest="ids", help="manifest id (repeatable)")
    parser.add_argument("--dest", default=str(REPO_ROOT / "bundle"))
    parser.add_argument("--force", action="store_true", help="replace existing files")
    parser.add_argument("--hash-only", action="store_true", help="stream and hash one entry; save nothing")
    parser.add_argument("--verify-all", action="store_true", help="stream and verify every selected entry; save nothing")
    parser.add_argument("--retries", type=int, default=5)
    parser.add_argument("--log", help="append logs to this file")
    parser.add_argument("--quiet", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logger = _setup_logging(args.log, args.quiet)
    try:
        manifest = load_manifest(args.manifest)
        entries = select_entries(manifest, profile=args.profile, ids=args.ids)
        if args.verify_all or args.hash_only:
            for entry in entries:
                verify_remote(entry, logger)
            return 0
        for entry in entries:
            fetch_entry(entry, args.dest, force=args.force, retries=args.retries, logger=logger)
        return 0
    except ManifestError as exc:
        logger.error("manifest error: %s", exc)
        return 2
    except (HashMismatchError, SizeMismatchError) as exc:
        logger.error("integrity error: %s", exc)
        return 2
    except DownloadError as exc:
        logger.error("download error: %s", exc)
        return 3
    except FetchError as exc:
        logger.error("fetch error: %s", exc)
        return 2
    except KeyboardInterrupt:
        logger.error("interrupted; partial files remain for resume")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
