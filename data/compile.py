#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Deterministic connectome connectivity compiler.

Pipeline:
    stream edges -> filter induced shard -> per-neuron fan-in normalize
    -> emit CSR float32 (indptr/indices/data) -> checksum

Supported inputs (`--input-format`):
    parquet       Eon/Shiu FlyWire v783 table (requires pyarrow)
                  columns: Presynaptic_Index, Postsynaptic_Index, Excitatory x Connectivity
    arrow-malecns MaleCNS v1.0 Arrow IPC weights + body annotations (requires pyarrow)
                  weights: body_pre, body_post, weight; annotations: bodyId
    arrow-banc    BANC v888 Arrow IPC edgelist + meta (requires pyarrow)
                  edgelist: pre, post, count, norm; meta: banc_888_id
    csv           dependency-free `pre_index,post_index,signed_weight` smoke fixture

Output is a content-addressed shard directory with little-endian binary arrays
and a deterministic JSON manifest. No timestamps are written. Running twice
with the same inputs and config produces byte-identical files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import statistics
import sys
from array import array
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data.manifest import ManifestError, check_commercial, load_manifest, manifest_sha256  # noqa: E402

ATTRIBUTION = ("FlyWire v783 data: FlyWire Consortium, CC BY 4.0 "
               "(Dorkenwald et al. 2024 Nature 634:124-138; Schlegel et al. 2024 Nature 634:139-152). "
               "See NOTICE and PROVENANCE.md.")
ATTRIBUTION_MALECNS = ("MaleCNS v1.0 data: Male Adult Nerve Cord connectome, CC BY 4.0 "
                       "(Berg et al. 2026 Cell 189:5504; male-cns.janelia.org). "
                       "See NOTICE and PROVENANCE.md.")
ATTRIBUTION_BANC = ("BANC v888 data: Brain and Nerve Cord connectome, CC BY 4.0 "
                    "(Bates et al. 2026 Nature; doi:10.7910/DVN/7WTH1N). "
                    "See NOTICE and PROVENANCE.md.")

DEFAULT_MANIFEST = REPO_ROOT / "data" / "manifest.yaml"
DEFAULT_INPUT = REPO_ROOT / "bundle" / "flywire" / "2025_Connectivity_783.parquet"
DEFAULT_NEURONS = REPO_ROOT / "bundle" / "flywire" / "2025_Completeness_783.csv"
DEFAULT_MALECNS_WEIGHTS = (REPO_ROOT / "bundle" / "malecns"
                           / "connectome-weights-male-cns-v1.0-minconf-0.5.feather")
DEFAULT_MALECNS_ANNOTATIONS = (REPO_ROOT / "bundle" / "malecns"
                               / "body-annotations-male-cns-v1.0-minconf-0.5.feather")
DEFAULT_BANC_EDGES = (REPO_ROOT / "bundle" / "banc"
                      / "banc_888_edgelist_simple_v3.feather")
DEFAULT_BANC_META = REPO_ROOT / "bundle" / "banc" / "banc_888_meta.feather"
DEFAULT_OUT = REPO_ROOT / "artifacts" / "compiled" / "flywire_v783"
INPUT_DEFAULTS = {
    "parquet": (DEFAULT_INPUT, DEFAULT_NEURONS),
    "csv": (DEFAULT_INPUT, DEFAULT_NEURONS),
    "arrow-malecns": (DEFAULT_MALECNS_WEIGHTS, DEFAULT_MALECNS_ANNOTATIONS),
    "arrow-banc": (DEFAULT_BANC_EDGES, DEFAULT_BANC_META),
}
NEURON_COLUMNS = {"arrow-malecns": "bodyId", "arrow-banc": "banc_888_id"}


def attribution_for(input_format: str) -> str:
    """Return the CC BY attribution line for the selected dataset format."""
    if input_format == "arrow-malecns":
        return ATTRIBUTION_MALECNS
    if input_format == "arrow-banc":
        return ATTRIBUTION_BANC
    return ATTRIBUTION


class CompileError(RuntimeError):
    """Typed compile failure."""


def sha256_file(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def read_neuron_ids(path: Path) -> list[int]:
    ids: list[int] = []
    with open(path, "r", encoding="utf-8") as fh:
        header = fh.readline()
        if not header:
            raise CompileError(f"empty neuron list: {path}")
        for line_no, line in enumerate(fh, start=2):
            line = line.strip()
            if not line:
                continue
            first = line.split(",", 1)[0].strip()
            try:
                ids.append(int(first))
            except ValueError as exc:
                raise CompileError(f"{path}:{line_no}: bad neuron id {first!r}") from exc
    if not ids:
        raise CompileError(f"no neuron ids in {path}")
    return ids


def write_le(path: Path, values: array) -> int:
    arr = array(values.typecode, values)
    if sys.byteorder != "little":
        arr.byteswap()
    data = arr.tobytes()
    path.write_bytes(data)
    return len(data)


def iter_edges_parquet(path: Path, start: int, count: int):
    try:
        import pyarrow.compute as pc  # type: ignore
        import pyarrow.parquet as pq  # type: ignore
    except ModuleNotFoundError as exc:
        raise CompileError(
            "pyarrow is required for Parquet input; install it with `pip install pyarrow`"
        ) from exc

    end = start + count
    pf = pq.ParquetFile(str(path))
    columns = ["Presynaptic_Index", "Postsynaptic_Index", "Excitatory x Connectivity"]
    for batch in pf.iter_batches(batch_size=1_048_576, columns=columns):
        pre = batch.column(0)
        post = batch.column(1)
        weight = batch.column(2)
        mask = pc.and_(
            pc.and_(pc.greater_equal(pre, start), pc.less(pre, end)),
            pc.and_(pc.greater_equal(post, start), pc.less(post, end)),
        )
        if not pc.any(mask).as_py():
            continue
        pre_list = pc.filter(pre, mask).to_pylist()
        post_list = pc.filter(post, mask).to_pylist()
        weight_list = pc.filter(weight, mask).to_pylist()
        for p, q, w in zip(pre_list, post_list, weight_list):
            yield int(p) - start, int(q) - start, float(w)


def _require_pyarrow():
    try:
        import pyarrow as pa  # type: ignore
        import pyarrow.compute as pc  # type: ignore
        import pyarrow.ipc as ipc  # type: ignore
    except ModuleNotFoundError as exc:
        raise CompileError(
            "pyarrow is required for Arrow IPC input; install it with `pip install pyarrow`"
        ) from exc
    return pa, pc, ipc


def read_neuron_ids_arrow(path: Path, column: str) -> list[int]:
    """Read ordered unique neuron ids from an Arrow IPC table column.

    Numeric ids and digit-only string ids (BANC body ids) are returned as
    ints sorted ascending so `neuron_ids.bin` is always little-endian int64.
    """
    _pa, _pc, ipc = _require_pyarrow()
    if not path.exists():
        raise CompileError(f"neuron list not found: {path}")
    reader = ipc.open_file(str(path))
    field_index = reader.schema.get_field_index(column)
    if field_index < 0:
        raise CompileError(f"{path}: missing column {column!r} (have {reader.schema.names})")
    seen: set[int] = set()
    for batch_index in range(reader.num_record_batches):
        values = reader.get_batch(batch_index).column(field_index).to_pylist()
        for value in values:
            if value is None:
                continue
            try:
                seen.add(int(value))
            except (TypeError, ValueError) as exc:
                raise CompileError(f"{path}: non-integer neuron id {value!r}") from exc
    if not seen:
        raise CompileError(f"no neuron ids in {path}")
    return sorted(seen)


def iter_edges_arrow_malecns(path: Path, start: int, count: int, subset_ids: list[int]):
    """Stream MaleCNS v1.0 weights (body_pre, body_post, weight) for one shard."""
    pa, pc, ipc = _require_pyarrow()
    index = {int(nid): offset for offset, nid in enumerate(subset_ids)}
    value_set = pa.array([int(nid) for nid in subset_ids], type=pa.int64())
    reader = ipc.open_file(str(path))
    names = reader.schema.names
    for column in ("body_pre", "body_post", "weight"):
        if column not in names:
            raise CompileError(f"{path}: missing column {column!r} (have {names})")
    pre_i = names.index("body_pre")
    post_i = names.index("body_post")
    weight_i = names.index("weight")
    for batch_index in range(reader.num_record_batches):
        batch = reader.get_batch(batch_index)
        pre = batch.column(pre_i)
        post = batch.column(post_i)
        mask = pc.and_(pc.is_in(pre, value_set=value_set), pc.is_in(post, value_set=value_set))
        if not pc.any(mask).as_py():
            continue
        weight = batch.column(weight_i)
        for p, q, w in zip(pc.filter(pre, mask).to_pylist(),
                           pc.filter(post, mask).to_pylist(),
                           pc.filter(weight, mask).to_pylist()):
            yield index[int(p)], index[int(q)], float(w)


def iter_edges_arrow_banc(path: Path, start: int, count: int, subset_ids: list[int]):
    """Stream BANC v888 edgelist (pre, post, norm or count) for one shard."""
    pa, pc, ipc = _require_pyarrow()
    index = {int(nid): offset for offset, nid in enumerate(subset_ids)}
    value_set = pa.array([str(nid) for nid in subset_ids], type=pa.string())
    reader = ipc.open_file(str(path))
    names = reader.schema.names
    for column in ("pre", "post"):
        if column not in names:
            raise CompileError(f"{path}: missing column {column!r} (have {names})")
    weight_name = "norm" if "norm" in names else "count"
    if weight_name not in names:
        raise CompileError(f"{path}: missing weight column 'norm' or 'count' (have {names})")
    pre_i = names.index("pre")
    post_i = names.index("post")
    weight_i = names.index(weight_name)
    for batch_index in range(reader.num_record_batches):
        batch = reader.get_batch(batch_index)
        pre = batch.column(pre_i)
        post = batch.column(post_i)
        mask = pc.and_(pc.is_in(pre, value_set=value_set), pc.is_in(post, value_set=value_set))
        if not pc.any(mask).as_py():
            continue
        weight = batch.column(weight_i)
        for p, q, w in zip(pc.filter(pre, mask).to_pylist(),
                           pc.filter(post, mask).to_pylist(),
                           pc.filter(weight, mask).to_pylist()):
            try:
                yield index[int(p)], index[int(q)], float(w)
            except (TypeError, ValueError) as exc:
                raise CompileError(f"{path}: non-integer BANC id in edge ({p!r}, {q!r})") from exc


def iter_edges_csv(path: Path, start: int, count: int):
    end = start + count
    with open(path, "r", encoding="utf-8") as fh:
        header = fh.readline()
        if not header:
            raise CompileError(f"empty CSV: {path}")
        for line_no, line in enumerate(fh, start=2):
            line = line.strip()
            if not line:
                continue
            parts = line.split(",")
            if len(parts) != 3:
                raise CompileError(f"{path}:{line_no}: expected pre,post,weight")
            p, q, w = int(parts[0]), int(parts[1]), float(parts[2])
            if start <= p < end and start <= q < end:
                yield p - start, q - start, w


def compile_shard(
    *,
    input_path: Path,
    neuron_ids: list[int],
    shard_index: int,
    start: int,
    count: int,
    target_fan_in_sum: float,
    out_dir: Path,
    input_bytes: int,
    manifest_sha: str,
    input_format: str,
) -> dict[str, Any]:
    incoming: list[dict[int, float]] = [dict() for _ in range(count)]
    if input_format == "parquet":
        edge_iter = iter_edges_parquet(input_path, start, count)
    elif input_format == "csv":
        edge_iter = iter_edges_csv(input_path, start, count)
    elif input_format == "arrow-malecns":
        edge_iter = iter_edges_arrow_malecns(input_path, start, count, neuron_ids[start:start + count])
    elif input_format == "arrow-banc":
        edge_iter = iter_edges_arrow_banc(input_path, start, count, neuron_ids[start:start + count])
    else:
        raise CompileError(f"unknown input format: {input_format}")
    raw_edges = 0
    for pre, post, weight in edge_iter:
        raw_edges += 1
        bucket = incoming[post]
        bucket[pre] = bucket.get(pre, 0.0) + weight

    indptr = array("i", [0])
    indices = array("i")
    data = array("f")
    fan_ins: list[float] = []
    for post in range(count):
        bucket = incoming[post]
        fan_in = sum(abs(w) for w in bucket.values())
        if fan_in > 0.0:
            fan_ins.append(fan_in)
            scale = target_fan_in_sum / fan_in
            for pre in sorted(bucket):
                indices.append(pre)
                data.append(bucket[pre] * scale)
        indptr.append(len(indices))

    shard_dir = out_dir / f"shard_{shard_index:05d}"
    shard_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, dict[str, Any]] = {}

    def emit(name: str, values: array) -> None:
        path = shard_dir / name
        size = write_le(path, values)
        files[name] = {"size_bytes": size, "sha256": sha256_file(path)}

    emit("neuron_ids.bin", array("q", neuron_ids[start : start + count]))
    emit("csr_indptr.bin", indptr)
    emit("csr_indices.bin", indices)
    emit("csr_data.bin", data)

    fan_stats = {
        "min": min(fan_ins) if fan_ins else 0.0,
        "max": max(fan_ins) if fan_ins else 0.0,
        "mean": (sum(fan_ins) / len(fan_ins)) if fan_ins else 0.0,
        "median": statistics.median(fan_ins) if fan_ins else 0.0,
        "nonzero_neurons": len(fan_ins),
    }
    payload_bytes = sum(info["size_bytes"] for info in files.values())
    ratio = input_bytes / payload_bytes if payload_bytes else 0.0
    meta = {
        "format_version": 1,
        "attribution": attribution_for(input_format),
        "source_manifest_sha256": manifest_sha,
        "compile_config": {
            "input_format": input_format,
            "shard_index": shard_index,
            "global_start": start,
            "n_neurons": count,
            "target_fan_in_sum": target_fan_in_sum,
            "dtype": "float32",
            "index_dtype": "int32",
        },
        "raw_edges_seen": raw_edges,
        "nnz": len(indices),
        "fan_in": fan_stats,
        "input_bytes": input_bytes,
        "output_bytes": payload_bytes,
        "ratio": round(ratio, 6),
        "files": files,
    }
    meta_path = shard_dir / "meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    meta_size = meta_path.stat().st_size
    meta_sha = sha256_file(meta_path)
    all_files = dict(files)
    all_files["meta.json"] = {"size_bytes": meta_size, "sha256": meta_sha}

    digest_lines = "".join(f"{name}:{all_files[name]['sha256']}\n" for name in sorted(all_files))
    artifact_sha = hashlib.sha256(digest_lines.encode("utf-8")).hexdigest()
    return {
        "shard_index": shard_index,
        "global_start": start,
        "n_neurons": count,
        "nnz": len(indices),
        "artifact_sha256": artifact_sha,
        "input_bytes": input_bytes,
        "output_bytes": payload_bytes,
        "total_output_bytes": payload_bytes + meta_size,
        "ratio": round(ratio, 6),
        "fan_in": fan_stats,
        "files": all_files,
        "raw_edges_seen": raw_edges,
    }


def load_existing_shard(out_dir: Path, shard_index: int, start: int, count: int,
                        manifest_sha: str, target_fan_in_sum: float, input_format: str,
                        input_bytes: int) -> dict[str, Any] | None:
    """S6: return an existing valid shard's manifest, or None if it must be rebuilt."""
    shard_dir = out_dir / f"shard_{shard_index:05d}"
    meta_path = shard_dir / "meta.json"
    if not meta_path.exists():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    cc = meta.get("compile_config", {})
    if meta.get("source_manifest_sha256") != manifest_sha:
        return None
    if cc.get("shard_index") != shard_index or cc.get("global_start") != start:
        return None
    if cc.get("n_neurons") != count or cc.get("input_format") != input_format:
        return None
    if cc.get("target_fan_in_sum") != target_fan_in_sum:
        return None
    if meta.get("input_bytes") != input_bytes:
        return None
    files = meta.get("files")
    if not isinstance(files, dict):
        return None
    for name, info in files.items():
        path = shard_dir / name
        try:
            if not path.exists() or path.stat().st_size != info.get("size_bytes"):
                return None
            if sha256_file(path) != info.get("sha256"):
                return None
        except OSError:
            return None
    meta_size = meta_path.stat().st_size
    meta_sha = sha256_file(meta_path)
    all_files = dict(files)
    all_files["meta.json"] = {"size_bytes": meta_size, "sha256": meta_sha}
    digest_lines = "".join(f"{name}:{all_files[name]['sha256']}\n" for name in sorted(all_files))
    artifact_sha = hashlib.sha256(digest_lines.encode("utf-8")).hexdigest()
    payload_bytes = int(meta.get("output_bytes", 0))
    return {
        "shard_index": shard_index,
        "global_start": start,
        "n_neurons": count,
        "nnz": int(meta.get("nnz", 0)),
        "artifact_sha256": artifact_sha,
        "input_bytes": input_bytes,
        "output_bytes": payload_bytes,
        "total_output_bytes": payload_bytes + meta_size,
        "ratio": float(meta.get("ratio", 0.0)),
        "fan_in": meta.get("fan_in", {}),
        "files": all_files,
        "raw_edges_seen": int(meta.get("raw_edges_seen", 0)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile FlyWire v783 connectivity into deterministic CSR shards.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    parser.add_argument("--input", default=None, help="edge table path (default depends on --input-format)")
    parser.add_argument("--neurons", default=None, help="neuron id source path (default depends on --input-format)")
    parser.add_argument("--input-format", choices=["parquet", "csv", "arrow-malecns", "arrow-banc"],
                        default="parquet")
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--subset", type=int, default=20_000, help="total neurons to compile; 0 = all")
    parser.add_argument("--shard-size", type=int, default=20_000)
    parser.add_argument("--target-fan-in-sum", type=float, default=1.0)
    parser.add_argument("--allow-low-ratio", action="store_true", help="permit output/input ratio under 20x")
    parser.add_argument("--commercial", action="store_true", help="refuse any CC BY-NC / non-commercial manifest entry")
    parser.add_argument("--resume", action="store_true", help="reuse valid existing shards without re-streaming their input")
    args = parser.parse_args(argv)

    try:
        manifest = Path(args.manifest)
        if not manifest.exists():
            raise CompileError(f"manifest not found: {manifest}")
        if args.commercial:
            try:
                check_commercial(load_manifest(manifest))
            except ManifestError as exc:
                raise CompileError(str(exc)) from exc
        manifest_sha = manifest_sha256(manifest)
        default_input, default_neurons = INPUT_DEFAULTS[args.input_format]
        input_path = Path(args.input) if args.input is not None else default_input
        neurons_path = Path(args.neurons) if args.neurons is not None else default_neurons
        if not input_path.exists():
            raise CompileError(f"input not found: {input_path} (run scripts/pull_core_bundle.py --profile full)")
        if not neurons_path.exists():
            raise CompileError(f"neuron list not found: {neurons_path}")
        if args.input_format in NEURON_COLUMNS:
            neuron_ids = read_neuron_ids_arrow(neurons_path, NEURON_COLUMNS[args.input_format])
        else:
            neuron_ids = read_neuron_ids(neurons_path)
        n_total = len(neuron_ids)
        if args.subset < 0 or args.shard_size <= 0:
            raise CompileError("subset must be >= 0 and shard-size must be > 0")
        target = n_total if args.subset == 0 else min(args.subset, n_total)
        if target <= 0:
            raise CompileError("nothing to compile")
        if args.target_fan_in_sum <= 0.0:
            raise CompileError("target-fan-in-sum must be > 0")
        input_bytes = input_path.stat().st_size + neurons_path.stat().st_size
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)

        shards: list[dict[str, Any]] = []
        total_output = 0
        for shard_index, start in enumerate(range(0, target, args.shard_size)):
            count = min(args.shard_size, target - start)
            reused = None
            if args.resume:
                reused = load_existing_shard(
                    out_dir, shard_index, start, count, manifest_sha,
                    args.target_fan_in_sum, args.input_format, input_bytes,
                )
            if reused is not None:
                shard = reused
            else:
                shard = compile_shard(
                    input_path=input_path,
                    neuron_ids=neuron_ids,
                    shard_index=shard_index,
                    start=start,
                    count=count,
                    target_fan_in_sum=args.target_fan_in_sum,
                    out_dir=out_dir,
                    input_bytes=input_bytes,
                    manifest_sha=manifest_sha,
                    input_format=args.input_format,
                )
            ratio = shard["ratio"]
            if ratio < 20.0 and not args.allow_low_ratio:
                raise CompileError(
                    f"shard {shard_index} ratio {ratio:.2f}x is under 20x; "
                    "reduce --subset/--shard-size or pass --allow-low-ratio for a full compile"
                )
            shards.append(shard)
            total_output += shard["total_output_bytes"]
            label = "reused" if reused is not None else "compiled"
            print(
                f"shard {shard_index:05d} ({label}): neurons={shard['n_neurons']} nnz={shard['nnz']} "
                f"output={shard['total_output_bytes']:,} bytes ratio={ratio:.2f}x "
                f"sha256={shard['artifact_sha256']}"
            )

        total_ratio = input_bytes / total_output if total_output else 0.0
        root = {
            "format_version": 1,
            "attribution": attribution_for(args.input_format),
            "commercial_build": bool(args.commercial),
            "source_manifest_sha256": manifest_sha,
            "input": {
                "path": input_path.name,
                "format": args.input_format,
                "size_bytes": input_path.stat().st_size,
                "neurons_file": neurons_path.name,
                "neurons_file_bytes": neurons_path.stat().st_size,
                "total_input_bytes": input_bytes,
            },
            "compile_config": {
                "subset": target,
                "shard_size": args.shard_size,
                "target_fan_in_sum": args.target_fan_in_sum,
                "normalization": "per_postsynaptic_fan_in_sum",
                "dtype": "float32",
                "index_dtype": "int32",
            },
            "n_shards": len(shards),
            "total_neurons": sum(s["n_neurons"] for s in shards),
            "total_nnz": sum(s["nnz"] for s in shards),
            "total_output_bytes": total_output,
            "input_bytes": input_bytes,
            "ratio": round(total_ratio, 6),
            "shards": shards,
        }
        root_path = out_dir / "artifact.json"
        root_path.write_text(json.dumps(root, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        root_sha = sha256_file(root_path)
        print(f"input_bytes={input_bytes:,} output_bytes={total_output:,} ratio={total_ratio:.2f}x")
        print(f"artifact_json_sha256={root_sha}")
        print(f"artifact_dir={out_dir}")
        return 0
    except CompileError as exc:
        print(f"compile error: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        print(f"compile error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
