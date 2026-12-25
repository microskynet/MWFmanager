"""Scan a Models directory and build weight-file records."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

WEIGHT_EXTS = {
    ".gguf", ".safetensors", ".bin", ".pt", ".pth", ".ckpt",
    ".awq", ".ggml", ".imatrix", ".onnx", ".model", ".sft",
}

# files that look like weights by ext but are indexes/manifests, not payloads
EXCLUDE_NAME_RE = re.compile(
    r".*\.index\.json$|^config\.json$|^tokenizer.*|^special_tokens.*|^generation_config\.json$",
    re.IGNORECASE,
)

# shard patterns: capture prefix, shard_index, shard_total, suffix(ext without leading dot in some forms)
SHARD_RE = re.compile(r"^(?P<prefix>.+?)-(?P<idx>\d{5})-of-(?P<total>\d{5})(?P<suffix>\.[^.]+(?:\.[^.]+)?)$", re.IGNORECASE)
# some names like foo.safetensors.00001-of-00002 (rare) - ignore for now


@dataclass
class Record:
    key: str
    author: str
    model: str
    repo_id: str
    weight_file: str          # display name (relative to model dir)
    main_file_path: str       # absolute path to main file (first shard / the file)
    main_dir: str             # directory containing main file
    payload_bytes: int = 0
    shared_bytes: int = 0
    total_bytes: int = 0
    shard_count: int = 1
    payload_files: list[str] = field(default_factory=list)


def _is_weight_file(p: Path) -> bool:
    name = p.name
    if EXCLUDE_NAME_RE.match(name):
        return False
    # skip .safetensors.index.json etc
    lname = name.lower()
    if lname.endswith(".index.json") or lname.endswith(".index.json.gz"):
        return False
    ext = p.suffix.lower()
    # handle double ext like .tar.gz? not for weights
    if ext in WEIGHT_EXTS:
        # avoid tiny metadata json-like mismatches
        return True
    # some files have no ext but are weighty (rare) - skip
    return False


def _shard_group_key(name: str) -> tuple[str, str] | None:
    m = SHARD_RE.match(name)
    if not m:
        return None
    prefix = m.group("prefix")
    total = m.group("total")
    suffix = m.group("suffix")
    return (f"{prefix}-of-{total}{suffix}", m.group("idx"))


def _safe_stat_size(p: Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return 0


def scan_models(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return (records, stats)."""
    root = root.resolve()
    stats: dict[str, Any] = {"root": str(root), "errors": [], "model_dirs": 0}
    if not root.exists():
        return [], stats

    # collect all files under root
    all_files: list[Path] = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for fn in filenames:
            all_files.append(Path(dirpath) / fn)

    # group files by model dir (author/model)
    # model_dir -> list[Path]
    model_files: dict[str, list[Path]] = {}
    for p in all_files:
        try:
            rel = p.resolve().relative_to(root)
        except Exception:
            continue
        parts = rel.parts
        if len(parts) < 3:
            # needs at least author/model/file
            continue
        author, model = parts[0], parts[1]
        model_dir_key = f"{author}/{model}"
        model_files.setdefault(model_dir_key, []).append(p)

    stats["model_dirs"] = len(model_files)
    records: list[Record] = []

    for repo_id, files in model_files.items():
        author, model = repo_id.split("/", 1)
        model_dir = root / author / model

        # identify weight files
        weight_files = [p for p in files if _is_weight_file(p)]
        non_weight_files = [p for p in files if not _is_weight_file(p)]

        # group shards
        # key -> list[(idx, Path)]
        shard_groups: dict[str, dict[str, Any]] = {}
        singles: list[Path] = []
        for p in weight_files:
            sg = _shard_group_key(p.name)
            if sg:
                gname, idx = sg
                # include relative dir within model to avoid collisions across subdirs
                try:
                    rel_parent = str(p.parent.resolve().relative_to(model_dir)).replace("\\", "/")
                except Exception:
                    rel_parent = "."
                gkey = f"{rel_parent}::{gname}"
                g = shard_groups.setdefault(gkey, {"name": gname, "rel_parent": rel_parent, "parts": []})
                g["parts"].append((idx, p))
            else:
                singles.append(p)

        # build record payload sets
        payload_by_record: dict[str, set[str]] = {}  # record key -> set of absolute file paths
        record_objs: list[Record] = []

        def make_record(main_path: Path, payload_paths: list[Path], shard_count: int) -> None:
            try:
                rel_to_model = main_path.resolve().relative_to(model_dir)
                weight_display = str(rel_to_model).replace("\\", "/")
            except Exception:
                weight_display = main_path.name
            key = f"{repo_id}::{weight_display}".lower()
            payload_bytes = sum(_safe_stat_size(x) for x in payload_paths)
            rec = Record(
                key=key,
                author=author,
                model=model,
                repo_id=repo_id,
                weight_file=weight_display,
                main_file_path=str(main_path.resolve()),
                main_dir=str(main_path.parent.resolve()),
                payload_bytes=payload_bytes,
                shard_count=shard_count,
                payload_files=[str(x.resolve()) for x in payload_paths],
            )
            payload_by_record[rec.key] = {str(x.resolve()) for x in payload_paths}
            record_objs.append(rec)

        for g in shard_groups.values():
            parts = sorted(g["parts"], key=lambda t: t[0])
            main = parts[0][1]
            make_record(main, [p for _, p in parts], len(parts))

        for p in singles:
            make_record(p, [p], 1)

        # compute shared deps for this model: all files in model dir that are NOT payload of any recognized weight record
        all_payload: set[str] = set()
        for s in payload_by_record.values():
            all_payload |= s
        shared_bytes = 0
        for p in files:
            sp = str(p.resolve())
            if sp not in all_payload:
                shared_bytes += _safe_stat_size(p)
        # also if there were NO recognized weight files but there are files, we skip creating records (nothing to show)
        # (but we don't create fake records)

        for rec in record_objs:
            rec.shared_bytes = shared_bytes
            rec.total_bytes = rec.payload_bytes + rec.shared_bytes
            records.append(rec)

    # sort default: author, model, size desc
    records.sort(key=lambda r: (r.author.lower(), r.model.lower(), -r.total_bytes, r.weight_file.lower()))

    stats["records"] = len(records)
    stats["authors"] = len({r.author.lower() for r in records})
    stats["models"] = len({r.repo_id.lower() for r in records})
    stats["total_bytes"] = sum(r.total_bytes for r in records)

    out = []
    for r in records:
        out.append({
            "key": r.key,
            "author": r.author,
            "model": r.model,
            "repo_id": r.repo_id,
            "weight_file": r.weight_file,
            "main_file_path": r.main_file_path,
            "main_dir": r.main_dir,
            "payload_bytes": r.payload_bytes,
            "shared_bytes": r.shared_bytes,
            "total_bytes": r.total_bytes,
            "shard_count": r.shard_count,
        })
    return out, stats
