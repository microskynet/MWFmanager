"""Local storage: settings + cached HF metadata + user-edited summaries."""
from __future__ import annotations

import copy
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

APP_NAME = "MWFmanager"
DATA_VERSION = 1


def _config_base() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA")
        return Path(base) if base else Path.home() / "AppData" / "Roaming"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return Path(xdg) if xdg else Path.home() / ".config"


def config_file() -> Path:
    return _config_base() / APP_NAME / "config.json"


def data_dir() -> Path:
    # store app data next to config by default; separate from model root
    return _config_base() / APP_NAME


def data_file() -> Path:
    return data_dir() / "data.json"


def default_data() -> dict[str, Any]:
    return {
        "version": DATA_VERSION,
        "settings": {
            "theme": "dark",
            "language": "",
            "model_root": "",  # empty => cwd / app dir
        },
        "records": {},   # key -> {summary, summary_manual, ...cached hf fields...}
        "repos": {},     # repo_id -> hf metadata cache
    }


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Store:
    def __init__(self) -> None:
        self.path = data_file()
        self.on_error: Callable[[str], None] | None = None
        self.last_error = ""
        self.data = self.load()

    def _fail(self, msg: str) -> None:
        self.last_error = msg
        if self.on_error:
            self.on_error(msg)

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return default_data()
        try:
            raw = json.loads(self.path.read_bytes().decode("utf-8-sig"))
        except Exception:
            # backup corrupt
            try:
                bak = self.path.with_suffix(".json.bak")
                bak.write_bytes(self.path.read_bytes())
            except Exception:
                pass
            return default_data()
        data = default_data()
        if not isinstance(raw, dict):
            return data
        settings = raw.get("settings")
        if isinstance(settings, dict):
            for k in ("theme", "language", "model_root"):
                v = settings.get(k)
                if isinstance(v, str):
                    data["settings"][k] = v
        records = raw.get("records")
        if isinstance(records, dict):
            clean: dict[str, Any] = {}
            for k, v in records.items():
                if not isinstance(k, str) or not isinstance(v, dict):
                    continue
                rec: dict[str, Any] = {}
                if isinstance(v.get("summary"), str):
                    rec["summary"] = v["summary"][:400]
                if isinstance(v.get("summary_manual"), bool):
                    rec["summary_manual"] = v["summary_manual"]
                clean[k] = rec
            data["records"] = clean
        repos = raw.get("repos")
        if isinstance(repos, dict):
            clean_repos: dict[str, Any] = {}
            for k, v in repos.items():
                if not isinstance(k, str) or not isinstance(v, dict):
                    continue
                clean_repos[k] = v
            data["repos"] = clean_repos
        return data

    def save(self) -> bool:
        tmp = None
        for attempt in range(2):
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".data-", suffix=".tmp")
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(self.data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.path)
                tmp = None
                self.last_error = ""
                return True
            except OSError as exc:
                if tmp and os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                    tmp = None
                if attempt == 0:
                    time.sleep(0.15)
                    continue
                self._fail(str(exc))
                return False
        return False

    def settings(self, key: str, default: Any = None) -> Any:
        return self.data.get("settings", {}).get(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        self.data.setdefault("settings", {})[key] = value
        self.save()

    def get_record_meta(self, key: str) -> dict[str, Any]:
        v = self.data.setdefault("records", {}).get(key)
        return copy.deepcopy(v) if isinstance(v, dict) else {}

    def set_record_meta(self, key: str, **fields: Any) -> None:
        rec = self.data.setdefault("records", {}).setdefault(key, {})
        rec.update(fields)
        self.save()

    def get_repo_cache(self, repo_id: str) -> dict[str, Any]:
        v = self.data.setdefault("repos", {}).get(repo_id)
        return copy.deepcopy(v) if isinstance(v, dict) else {}

    def set_repo_cache(self, repo_id: str, meta: dict[str, Any]) -> None:
        self.data.setdefault("repos", {})[repo_id] = meta
        self.save()

    def cleanup_records(self, valid_keys: set[str]) -> None:
        records = self.data.setdefault("records", {})
        stale = [k for k in records if k not in valid_keys]
        for k in stale:
            del records[k]
        if stale:
            self.save()
