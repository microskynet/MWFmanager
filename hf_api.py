"""Fetch Hugging Face model metadata in a background thread."""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any

from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

API_ROOT = "https://huggingface.co/api/models"
USER_AGENT = "MWFmanager/1.0 (local model weights manager)"
TIMEOUT = 15


class ApiError(Exception):
    def __init__(self, message: str, status: int = 0) -> None:
        super().__init__(message)
        self.status = status


def _get_json(url: str, cancel: threading.Event | None = None) -> Any:
    if cancel is not None and cancel.is_set():
        raise ApiError("cancelled")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return json.loads(body) if body.strip() else None
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            err = json.loads(exc.read().decode("utf-8", errors="replace"))
            if isinstance(err, dict):
                detail = str(err.get("error") or err.get("message") or "")
        except Exception:
            pass
        if exc.code == 404:
            raise ApiError("not found", 404) from exc
        if exc.code == 429:
            raise ApiError("rate limited", 429) from exc
        raise ApiError(detail or f"HTTP {exc.code}", exc.code) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = exc.reason if hasattr(exc, "reason") else exc
        raise ApiError(f"network error: {reason}") from exc
    except json.JSONDecodeError as exc:
        raise ApiError(f"parse error: {exc}") from exc


def _get_text(url: str, limit: int = 20000, cancel: threading.Event | None = None) -> str:
    if cancel is not None and cancel.is_set():
        raise ApiError("cancelled")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.read(limit).decode("utf-8", errors="replace")
    except Exception:
        return ""


def _infer_modality(data: dict[str, Any]) -> str:
    pipeline = str(data.get("pipeline_tag") or "").lower()
    tags = {str(t).lower() for t in (data.get("tags") or []) if isinstance(t, (str, int, float))}
    card = data.get("cardData") if isinstance(data.get("cardData"), dict) else {}
    lib = str(data.get("library_name") or "").lower()

    text_keys = {"text-generation", "text2text-generation", "fill-mask", "question-answering",
                 "summarization", "translation", "conversational", "feature-extraction", "token-classification"}
    img_keys = {"text-to-image", "image-to-image", "image-generation", "unconditional-image-generation",
                "image-segmentation", "object-detection", "depth-estimation"}
    audio_keys = {"automatic-speech-recognition", "text-to-speech", "audio-classification",
                  "text-to-audio", "audio-to-audio", "voice-activity-detection"}
    video_keys = {"text-to-video", "image-to-video", "video-classification"}
    multimodal_keys = {"image-text-to-text", "visual-question-answering", "document-question-answering",
                       "video-text-to-text", "any-to-any", "image-to-text", "multimodal"}

    all_keys = tags | ({pipeline} if pipeline else set())
    has_text = bool(all_keys & text_keys)
    has_img = bool(all_keys & img_keys)
    has_audio = bool(all_keys & audio_keys)
    has_video = bool(all_keys & video_keys)
    has_mm = bool(all_keys & multimodal_keys)

    # config hints
    cfg = data.get("config") if isinstance(data.get("config"), dict) else {}
    if isinstance(cfg, dict):
        modalities = cfg.get("modalities") or cfg.get("model_type")
        if isinstance(modalities, list):
            mset = {str(x).lower() for x in modalities}
            if {"text", "image"}.issubset(mset) or {"vision", "text"}.issubset(mset):
                has_mm = True
        if cfg.get("vision_config") or cfg.get("visual_encoder") or cfg.get("image_encoder"):
            if has_text or pipeline == "text-generation":
                has_mm = True

    if has_mm or (has_text and has_img) or (has_text and has_video):
        return "multimodal"
    if has_video:
        return "video"
    if has_audio:
        return "audio"
    if has_img:
        return "image"
    if has_text or pipeline in ("", "text-generation"):
        # many LLMs have no pipeline_tag but are text
        if pipeline in text_keys or "llama" in str(data.get("modelId") or "").lower() or "gpt" in str(data.get("modelId") or "").lower() or "qwen" in str(data.get("modelId") or "").lower():
            return "text"
        if pipeline:
            return "text"
    # fallback from tags
    if "diffusion" in " ".join(tags) or "stable-diffusion" in " ".join(tags):
        return "image"
    if pipeline:
        return "text"
    return ""


def _infer_moe(data: dict[str, Any]) -> str:
    tags = {str(t).lower() for t in (data.get("tags") or [])}
    if "moe" in tags or "mixture-of-experts" in tags:
        return "yes"
    cfg = data.get("config") if isinstance(data.get("config"), dict) else {}
    if isinstance(cfg, dict):
        for k in ("num_local_experts", "num_experts", "n_routed_experts", "num_experts_per_tok", "n_shared_experts"):
            v = cfg.get(k)
            if isinstance(v, int) and v > 1:
                return "yes"
            if isinstance(v, list) and len(v) > 1:
                return "yes"
        # some nested configs
        for sub in ("text_config", "llm_config", "model_config"):
            s = cfg.get(sub)
            if isinstance(s, dict):
                for k in ("num_local_experts", "num_experts", "n_routed_experts", "num_experts_per_tok"):
                    v = s.get(k)
                    if isinstance(v, int) and v > 1:
                        return "yes"
        # explicit architectures
        archs = cfg.get("architectures") or []
        if isinstance(archs, list) and any("moe" in str(a).lower() for a in archs):
            return "yes"
    # model name hint
    name = str(data.get("modelId") or "").lower()
    if re.search(r"(^|[^a-z])moe([^a-z]|$)|mixtral|deepseek.*moe|qwen.*moe", name):
        return "yes"
    # if we got config but no expert signals, likely dense
    if cfg:
        return "no"
    return ""


def _infer_architecture_api(data: dict[str, Any]) -> str:
    cfg = data.get("config") if isinstance(data.get("config"), dict) else {}
    archs = cfg.get("architectures") if isinstance(cfg, dict) else None
    if isinstance(archs, list) and archs:
        a = str(archs[0]).strip()
        a = re.sub(r'ForCausalLM$|ForConditionalGeneration$|Model$', '', a)
        a = re.sub(r'([a-z])([A-Z])', r'\1 \2', a).strip()
        return a
    card = data.get("cardData") if isinstance(data.get("cardData"), dict) else {}
    for key in ("architecture", "architectures"):
        v = card.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
        if isinstance(v, list) and v:
            return str(v[0]).strip()
    return ""


def _infer_params_b_api(data: dict[str, Any]) -> float | None:
    cfg = data.get("config") if isinstance(data.get("config"), dict) else {}
    if isinstance(cfg, dict):
        for k in ("num_parameters", "n_params", "params"):
            v = cfg.get(k)
            if isinstance(v, (int, float)) and 0 < v < 1e14:
                return float(v) / 1_000_000_000.0
    blob = " ".join([
        str(data.get("modelId") or ""),
        str(data.get("id") or ""),
        " ".join(str(x) for x in (data.get("tags") or [])),
    ])
    m = re.search(r'(?<![A-Za-z0-9])(\d+(?:\.\d+)?)\s*[Bb](?:\s*[-_/ ]\s*A\d+(?:\.\d+)?\s*[Bb])?(?![A-Za-z0-9])', blob)
    if m:
        try:
            v = float(m.group(1))
            if 0 < v < 100000:
                return v
        except Exception:
            pass
    m = re.search(r'(?<![A-Za-z0-9])(\d+)\s*[xX]\s*(\d+(?:\.\d+)?)\s*[Bb](?![A-Za-z0-9])', blob)
    if m:
        try:
            return float(m.group(1)) * float(m.group(2))
        except Exception:
            pass
    m = re.search(r'(?<![A-Za-z0-9])(\d+(?:\.\d+)?)\s*[Mm](?![A-Za-z0-9])', blob)
    if m:
        try:
            v = float(m.group(1)) / 1000.0
            if 0 < v < 100000:
                return v
        except Exception:
            pass
    return None


def _clean_text(s: str) -> str:
    s = re.sub(r"```.*?```", " ", s, flags=re.DOTALL)
    s = re.sub(r"`[^`]+`", " ", s)
    s = re.sub(r"!\[[^\]]*\]\([^\)]*\)", " ", s)
    s = re.sub(r"\[[^\]]*\]\([^\)]*\)", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"^#{1,6}\s*", "", s, flags=re.MULTILINE)
    s = re.sub(r"[*_~>#|-]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _summary_from_readme(text: str, limit: int = 200) -> str:
    if not text:
        return ""
    # skip yaml front matter
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            text = text[end + 4:]
    # find first meaningful paragraph
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            if lines:
                break
            continue
        if line.startswith("#"):
            # use heading only if nothing else
            if not lines:
                cleaned = _clean_text(line)
                if cleaned:
                    lines.append(cleaned)
            continue
        if line.startswith("|") or line.startswith("!"):
            continue
        cleaned = _clean_text(line)
        if cleaned:
            lines.append(cleaned)
            if len(" ".join(lines)) >= limit:
                break
    out = " ".join(lines).strip()
    if len(out) > limit:
        out = out[:limit].rstrip(" ,.;:，。；：") + "…"
    return out


def _compose_summary(data: dict[str, Any], readme_text: str, lang: str) -> str:
    # prefer readme
    s = _summary_from_readme(readme_text, 200)
    if s and len(s) >= 20:
        return s
    model_id = str(data.get("modelId") or "")
    pipeline = str(data.get("pipeline_tag") or "")
    tags = [str(t) for t in (data.get("tags") or []) if isinstance(t, (str, int, float))]
    license_tag = ""
    for t0 in tags:
        if t0.lower().startswith("license:"):
            license_tag = t0.split(":", 1)[1]
            break
    # parameter/quant hints from tags/name
    hints = []
    name_lower = model_id.lower()
    for pat, label in [("gguf", "GGUF"), ("gptq", "GPTQ"), ("awq", "AWQ"), ("exl2", "EXL2"), ("mlx", "MLX")]:
        if pat in name_lower or pat in [x.lower() for x in tags]:
            hints.append(label)
            break
    for q in ("Q8_0","Q6_K","Q5_K_M","Q5_K_S","Q4_K_M","Q4_K_S","Q4_0","Q3_K_M","Q2_K","IQ4_XS"):
        if q.lower() in name_lower:
            hints.append(q)
            break
    archs = []
    cfg = data.get("config") if isinstance(data.get("config"), dict) else {}
    if isinstance(cfg, dict):
        a = cfg.get("architectures")
        if isinstance(a, list) and a:
            archs.append(str(a[0]))
    moe = _infer_moe(data)
    parts = []
    if lang == "zh":
        base = f"Hugging Face 模型 {model_id}。"
        if pipeline:
            base += f"任务：{pipeline}。"
        if moe == "yes":
            base += "架构：MoE 混合专家。"
        elif archs:
            base += f"架构：{archs[0]}。"
        if hints:
            base += f"格式/量化：{'/'.join(hints[:2])}。"
        if license_tag:
            base += f"许可：{license_tag}。"
        parts.append(base)
    else:
        base = f"Hugging Face model {model_id}."
        if pipeline:
            base += f" Task: {pipeline}."
        if moe == "yes":
            base += " Architecture: MoE."
        elif archs:
            base += f" Architecture: {archs[0]}."
        if hints:
            base += f" Format/quant: {'/'.join(hints[:2])}."
        if license_tag:
            base += f" License: {license_tag}."
        parts.append(base)
    out = " ".join(parts).strip()
    return out[:200]


def fetch_repo_meta(repo_id: str, lang: str = "zh", cancel: threading.Event | None = None) -> dict[str, Any]:
    url = f"{API_ROOT}/{repo_id}"
    data = _get_json(url, cancel)
    if not isinstance(data, dict):
        raise ApiError("empty response")

    # try readme for summary
    readme = _get_text(f"https://huggingface.co/{repo_id}/raw/main/README.md", limit=30000, cancel=cancel)

    likes = data.get("likes")
    downloads = data.get("downloads")
    created = data.get("createdAt") or data.get("created_at") or ""
    age_days = None
    if created:
        try:
            dt = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            age_days = max(0, (datetime.now(timezone.utc) - dt).days)
        except Exception:
            age_days = None

    modality = _infer_modality(data)
    moe = _infer_moe(data)
    summary = _compose_summary(data, readme, lang)
    architecture = _infer_architecture_api(data)
    params_b = _infer_params_b_api(data)

    return {
        "repo_id": str(data.get("modelId") or repo_id),
        "likes": likes if isinstance(likes, int) else None,
        "downloads": downloads if isinstance(downloads, int) else None,
        "created_at": str(created)[:40],
        "age_days": age_days,
        "modality": modality,
        "moe": moe,
        "architecture": architecture,
        "params_b": params_b,
        "summary": summary,
        "pipeline_tag": str(data.get("pipeline_tag") or ""),
        "fetched_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "error": "",
    }


class FetchWorker(QObject):
    fetched = pyqtSignal(dict)
    failed = pyqtSignal(str, str)
    progress = pyqtSignal(int, int, str)
    batch_done = pyqtSignal()

    def __init__(self) -> None:
        super().__init__()
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    @pyqtSlot(list, str)
    def fetch_batch(self, repo_ids: list[str], lang: str) -> None:
        self._cancel.clear()
        total = len(repo_ids)
        for idx, repo_id in enumerate(repo_ids, start=1):
            if self._cancel.is_set():
                break
            self.progress.emit(idx, total, repo_id)
            try:
                meta = fetch_repo_meta(repo_id, lang=lang, cancel=self._cancel)
                self.fetched.emit(meta)
            except ApiError as exc:
                self.failed.emit(repo_id, str(exc))
                # if rate limited, stop
                if exc.status == 429:
                    break
            except Exception as exc:  # noqa: BLE001
                self.failed.emit(repo_id, str(exc))
            # be gentle
            time.sleep(0.05)
        self._cancel.clear()
        self.batch_done.emit()


class FetchManager(QObject):
    request_fetch = pyqtSignal(list, str)
    fetched = pyqtSignal(dict)
    failed = pyqtSignal(str, str)
    progress = pyqtSignal(int, int, str)
    batch_done = pyqtSignal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.thread = QThread(self)
        self.worker = FetchWorker()
        self.worker.moveToThread(self.thread)
        self.request_fetch.connect(self.worker.fetch_batch)
        self.worker.fetched.connect(self.fetched)
        self.worker.failed.connect(self.failed)
        self.worker.progress.connect(self.progress)
        self.worker.batch_done.connect(self.batch_done)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.start()

    def submit(self, repo_ids: list[str], lang: str) -> None:
        if repo_ids:
            self.request_fetch.emit(repo_ids, lang)

    def cancel(self) -> None:
        self.worker.cancel()

    def shutdown(self) -> None:
        self.cancel()
        self.thread.quit()
        if not self.thread.wait(2500):
            self.thread.terminate()
            self.thread.wait(1000)
