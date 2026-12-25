"""Scan a Models directory and build weight-file records."""
from __future__ import annotations

import json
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

QUANT_PATTERNS = [
    ('IQ4_XS','IQ4_XS'),('IQ4_NL','IQ4_NL'),('IQ3_XXS','IQ3_XXS'),('IQ2_XXS','IQ2_XXS'),
    ('Q8_0','Q8_0'),('Q6_K_L','Q6_K_L'),('Q6_K','Q6_K'),('Q5_K_M','Q5_K_M'),('Q5_K_S','Q5_K_S'),('Q5_K_L','Q5_K_L'),('Q5_1','Q5_1'),('Q5_0','Q5_0'),
    ('Q4_K_M','Q4_K_M'),('Q4_K_S','Q4_K_S'),('Q4_K_L','Q4_K_L'),('Q4_1','Q4_1'),('Q4_0','Q4_0'),
    ('Q3_K_XL','Q3_K_XL'),('Q3_K_L','Q3_K_L'),('Q3_K_M','Q3_K_M'),('Q3_K_S','Q3_K_S'),
    ('Q2_K_L','Q2_K_L'),('Q2_K','Q2_K'),('BF16','BF16'),('FP16','FP16'),('F16','F16'),('FP32','FP32'),('F32','F32'),('FP8','FP8'),('INT8','INT8'),('INT4','INT4'),('NF4','NF4'),('W8A8','W8A8'),('W4A16','W4A16'),
    ('GPTQ','GPTQ'),('AWQ','AWQ'),('EXL2','EXL2'),('GGUF','GGUF'),
]

ARCH_MAP = [
    ('qwen3','Qwen3'),('qwen2.5','Qwen2.5'),('qwen2','Qwen2'),('qwen','Qwen'),
    ('llama-3.3','Llama 3.3'),('llama-3.2','Llama 3.2'),('llama-3.1','Llama 3.1'),('llama3.3','Llama 3.3'),('llama3.2','Llama 3.2'),('llama3.1','Llama 3.1'),('llama3','Llama 3'),('llama-3','Llama 3'),('llama2','Llama 2'),('llama-2','Llama 2'),('llama','Llama'),
    ('mistral','Mistral'),('mixtral','Mixtral'),('gemma3','Gemma 3'),('gemma2','Gemma 2'),('gemma','Gemma'),
    ('phi-4','Phi-4'),('phi4','Phi-4'),('phi-3.5','Phi-3.5'),('phi3.5','Phi-3.5'),('phi-3','Phi-3'),('phi3','Phi-3'),('phi','Phi'),
    ('deepseek-v3','DeepSeek-V3'),('deepseek-r1','DeepSeek-R1'),('deepseek-v2','DeepSeek-V2'),('deepseek','DeepSeek'),
    ('glm-4','GLM-4'),('glm4','GLM-4'),('glm','GLM'),('chatglm','ChatGLM'),('yi-','Yi'),('internlm2','InternLM2'),('internlm','InternLM'),
    ('baichuan2','Baichuan2'),('baichuan','Baichuan'),('command-r','Command-R'),('command','Command'),
    ('stable-diffusion-3','SD3'),('stable-diffusion-xl','SDXL'),('stable-diffusion','Stable Diffusion'),('sdxl','SDXL'),
    ('flux','FLUX'),('whisper','Whisper'),('bert','BERT'),('clip','CLIP'),
    ('gpt-oss','GPT-OSS'),('gpt2','GPT-2'),('gpt-j','GPT-J'),('gptj','GPT-J'),
    ('kimi','Kimi'),('minicpm','MiniCPM'),('internvl','InternVL'),('llava','LLaVA'),('cogvlm','CogVLM'),
    ('starcoder','StarCoder'),('codestral','Codestral'),('nemotron','Nemotron'),('exaone','EXAONE'),('granite','Granite'),
    ('falcon','Falcon'),('bloom','BLOOM'),('olmo','OLMo'),('mamba','Mamba'),('rwkv','RWKV'),
    ('smolvlm','SmolVLM'),('smollm','SmolLM'),
]

def infer_quant(*names: str) -> str:
    blob = ' '.join([n for n in names if n]).upper()
    # prefer explicit full GGUF quant tokens (e.g. Q5_K_M, IQ4_XS, Q4_0)
    m = re.search(r'(?<![A-Z0-9_])((?:IQ|Q)[2-9](?:_[A-Z0-9]+)*|[BF]F16|FP16|FP32|FP8|INT8|INT4|NF4)(?![A-Z0-9_])', blob)
    if m:
        return m.group(1)
    for pat, label in QUANT_PATTERNS:
        if re.search(r'(?<![A-Z0-9_])' + re.escape(pat.upper()) + r'(?![A-Z0-9_])', blob):
            return label
    return ''

def infer_params_b(*names: str) -> float | None:
    blob = ' '.join([n for n in names if n])
    # total like 235B-A22B => 235B
    m = re.search(r'(?<![A-Za-z0-9])(\d+(?:\.\d+)?)\s*[Bb](?:\s*[-_/ ]\s*A\d+(?:\.\d+)?\s*[Bb])?(?![A-Za-z0-9])', blob)
    if m:
        try:
            v = float(m.group(1))
            if 0 < v < 100000:
                return v
        except Exception:
            pass
    # MoE active-total like A22B not matched above; try 8x7B
    m = re.search(r'(?<![A-Za-z0-9])(\d+)\s*[xX]\s*(\d+(?:\.\d+)?)\s*[Bb](?![A-Za-z0-9])', blob)
    if m:
        try:
            return float(m.group(1)) * float(m.group(2))
        except Exception:
            pass
    # million params
    m = re.search(r'(?<![A-Za-z0-9])(\d+(?:\.\d+)?)\s*[Mm](?![A-Za-z0-9])', blob)
    if m:
        try:
            v = float(m.group(1)) / 1000.0
            if 0 < v < 100000:
                return v
        except Exception:
            pass
    return None

def infer_architecture(*names: str) -> str:
    blob = ' '.join([n for n in names if n]).lower()
    for pat, label in ARCH_MAP:
        if pat in blob:
            return label
    return ''

def _read_local_config(model_dir: Path) -> dict[str, Any]:
    for name in ("config.json", "params.json", "model_index.json"):
        p = model_dir / name
        if not p.exists():
            continue
        try:
            data = json.loads(p.read_text(encoding='utf-8', errors='replace'))
            if isinstance(data, dict):
                return data
        except Exception:
            continue
    return {}

def infer_from_config(config: dict[str, Any]) -> tuple[str, float | None]:
    if not config:
        return "", None
    arch = ""
    archs = config.get("architectures")
    if isinstance(archs, list) and archs:
        a = str(archs[0])
        # normalize common HF arch names
        a = re.sub(r'ForCausalLM$|ForConditionalGeneration$|Model$', '', a)
        a = re.sub(r'([a-z])([A-Z])', r'\1 \2', a).strip()
        # map a few common ones
        aliases = {
            'Qwen2': 'Qwen2', 'Qwen3': 'Qwen3', 'Llama': 'Llama', 'Mistral': 'Mistral', 'Mixtral': 'Mixtral',
            'Gemma': 'Gemma', 'Gemma2': 'Gemma 2', 'Gemma3': 'Gemma 3', 'Phi3': 'Phi-3', 'Phi': 'Phi',
            'Deepseek V2': 'DeepSeek-V2', 'Deepseek V3': 'DeepSeek-V3', 'ChatGLM': 'ChatGLM', 'Glm4': 'GLM-4', 'GPT2': 'GPT-2',
        }
        arch = aliases.get(a.replace(' ', ''), a.replace('  ', ' '))
    params_b = None
    # direct param count fields
    for k in ("num_parameters", "n_params", "params"):
        v = config.get(k)
        if isinstance(v, (int, float)) and v > 0:
            params_b = float(v) / 1_000_000_000.0
            break
    if params_b is None:
        # estimate from hidden/heads/layers (very rough; only when obvious) - skip to avoid wrong numbers
        pass
    return arch, params_b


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
    architecture: str = ""
    params_b: float | None = None   # billions, if known
    quant: str = ""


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
            names_for_infer = [weight_display, model, main_path.name]
            quant = infer_quant(*names_for_infer)
            params_b = infer_params_b(*names_for_infer)
            arch = infer_architecture(*names_for_infer)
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
                architecture=arch,
                params_b=params_b,
                quant=quant,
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
        for s_payload in payload_by_record.values():
            all_payload |= s_payload
        shared_bytes = 0
        for p in files:
            sp = str(p.resolve())
            if sp not in all_payload:
                shared_bytes += _safe_stat_size(p)
        # also if there were NO recognized weight files but there are files, we skip creating records (nothing to show)
        # (but we don't create fake records)

        # local config inference fallback
        cfg = _read_local_config(model_dir)
        cfg_arch, cfg_params = infer_from_config(cfg)

        for rec in record_objs:
            rec.shared_bytes = shared_bytes
            rec.total_bytes = rec.payload_bytes + rec.shared_bytes
            if not rec.architecture and cfg_arch:
                rec.architecture = cfg_arch
            if rec.params_b is None and cfg_params is not None:
                rec.params_b = cfg_params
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
            "architecture": r.architecture,
            "params_b": r.params_b,
            "quant": r.quant,
        })
    return out, stats
