# SPDX-License-Identifier: Apache-2.0
"""Manifest loader and validator.

`data/manifest.yaml` is the single source of truth for source files and code
repositories. PyYAML is used when available; a tiny stdlib-only parser handles
the restricted manifest subset so the cross-platform bundle puller works on a
bare Python install.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

ALLOWED_TIERS = {"stream", "compile_only", "release", "kaggle"}
REQUIRED_FILE_KEYS = {
    "id",
    "url",
    "license",
    "retrieved",
    "sha256",
    "size_bytes",
    "minconf",
    "consumers",
    "tier",
    "filename",
}
REQUIRED_REPO_KEYS = {"id", "url", "ref", "license", "retrieved", "profiles", "dest"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ManifestError(ValueError):
    """Raised when the manifest is missing, malformed, or fails validation."""


def manifest_sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(path: str | Path) -> dict[str, Any]:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    data: Any
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text)
    except ModuleNotFoundError:
        data = mini_yaml(text)
    validate_manifest(data)
    return data


def validate_manifest(data: Any) -> None:
    if not isinstance(data, dict):
        raise ManifestError("manifest root must be a mapping")
    if data.get("version") != 1:
        raise ManifestError(f"unsupported manifest version: {data.get('version')!r}")
    files = data.get("files")
    repos = data.get("repos", [])
    if not isinstance(files, list) or not files:
        raise ManifestError("manifest.files must be a non-empty list")
    if not isinstance(repos, list):
        raise ManifestError("manifest.repos must be a list")

    seen: set[str] = set()
    for index, entry in enumerate(files):
        if not isinstance(entry, dict):
            raise ManifestError(f"files[{index}] must be a mapping")
        missing = REQUIRED_FILE_KEYS - set(entry)
        if missing:
            raise ManifestError(f"files[{index}] missing keys: {sorted(missing)}")
        if entry["id"] in seen:
            raise ManifestError(f"duplicate id: {entry['id']}")
        seen.add(entry["id"])
        if entry["tier"] not in ALLOWED_TIERS:
            raise ManifestError(f"{entry['id']}: invalid tier {entry['tier']!r}")
        if not ISO_DATE.match(str(entry["retrieved"])):
            raise ManifestError(f"{entry['id']}: retrieved must be YYYY-MM-DD")
        if not HEX64.match(str(entry["sha256"])):
            raise ManifestError(f"{entry['id']}: sha256 must be 64 lowercase hex chars")
        if not isinstance(entry["size_bytes"], int) or entry["size_bytes"] <= 0:
            raise ManifestError(f"{entry['id']}: size_bytes must be a positive int")
        if not isinstance(entry["consumers"], list) or not entry["consumers"]:
            raise ManifestError(f"{entry['id']}: consumers must be a non-empty list")
        if not isinstance(entry.get("profiles", []), list):
            raise ManifestError(f"{entry['id']}: profiles must be a list")

    for index, repo in enumerate(repos):
        if not isinstance(repo, dict):
            raise ManifestError(f"repos[{index}] must be a mapping")
        missing = REQUIRED_REPO_KEYS - set(repo)
        if missing:
            raise ManifestError(f"repos[{index}] missing keys: {sorted(missing)}")
        if repo["id"] in seen:
            raise ManifestError(f"duplicate id: {repo['id']}")
        seen.add(repo["id"])
        if not ISO_DATE.match(str(repo["retrieved"])):
            raise ManifestError(f"{repo['id']}: retrieved must be YYYY-MM-DD")
        if not isinstance(repo["profiles"], list) or not repo["profiles"]:
            raise ManifestError(f"{repo['id']}: profiles must be a non-empty list")


def is_noncommercial_license(license_value: Any) -> bool:
    """Return True for CC BY-NC or other non-commercial license markers."""
    text = re.sub(r"[\s_]+", "-", str(license_value).upper())
    return ("BY-NC" in text or "NONCOMMERCIAL" in text or "NON-COMMERCIAL" in text
            or text.endswith("-NC") or text.startswith("NC-") or text == "NC")


def check_commercial(manifest: dict[str, Any]) -> None:
    """L4: refuse a commercial build if any selected entry is non-commercial."""
    violations: list[str] = []
    for kind in ("files", "repos"):
        for entry in manifest.get(kind, []):
            if is_noncommercial_license(entry.get("license", "")):
                violations.append(f"{entry.get('id', '?')} ({entry.get('license')})")
    if violations:
        raise ManifestError("commercial build refuses non-commercial entries: " + ", ".join(violations))


def select_entries(
    manifest: dict[str, Any],
    profile: str | None = None,
    ids: list[str] | None = None,
    kind: str = "files",
) -> list[dict[str, Any]]:
    entries = manifest.get(kind, [])
    if ids:
        wanted = set(ids)
        selected = [e for e in entries if e["id"] in wanted]
        found = {e["id"] for e in selected}
        missing = sorted(wanted - found)
        if missing:
            raise ManifestError(f"unknown ids: {', '.join(missing)}")
        return selected
    if profile and profile != "all":
        selected = [e for e in entries if profile in e.get("profiles", [])]
        if not selected:
            raise ManifestError(f"no {kind} entries for profile {profile!r}")
        return selected
    return list(entries)


def _strip_comment(line: str) -> str:
    in_string = False
    escaped = False
    for i, ch in enumerate(line):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "#" and (i == 0 or line[i - 1].isspace()):
            return line[:i]
    return line


def _split_inline(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    depth = 0
    in_string = False
    escaped = False
    for i, ch in enumerate(text):
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
            continue
        if ch == '"':
            in_string = True
        elif ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    parts.append(text[start:].strip())
    return parts


def _parse_scalar(text: str) -> Any:
    text = text.strip()
    if not text:
        return ""
    if text.startswith('"') and text.endswith('"'):
        return json.loads(text)
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in _split_inline(inner)]
    if text in ("true", "false"):
        return text == "true"
    if text in ("null", "~"):
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def mini_yaml(text: str) -> dict[str, Any]:
    """Parse the restricted YAML subset used by manifest.yaml."""
    data: dict[str, Any] = {}
    current_list: list[dict[str, Any]] | None = None
    current_item: dict[str, Any] | None = None
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        stripped = line.strip()
        if indent == 0:
            current_item = None
            if ":" not in stripped:
                raise ManifestError(f"line {line_no}: expected 'key:'")
            key, rest = stripped.split(":", 1)
            key = key.strip()
            rest = rest.strip()
            if rest:
                data[key] = _parse_scalar(rest)
                current_list = None
            else:
                current_list = []
                data[key] = current_list
            continue
        if current_list is None:
            raise ManifestError(f"line {line_no}: indented content without a list key")
        if stripped.startswith("- "):
            if ":" not in stripped[2:]:
                raise ManifestError(f"line {line_no}: list item must be a mapping")
            key, rest = stripped[2:].split(":", 1)
            current_item = {key.strip(): _parse_scalar(rest)}
            current_list.append(current_item)
        else:
            if current_item is None or ":" not in stripped:
                raise ManifestError(f"line {line_no}: expected 'key: value'")
            key, rest = stripped.split(":", 1)
            current_item[key.strip()] = _parse_scalar(rest)
    return data
