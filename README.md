# MWFmanager (Model Weights File Manager)

A local desktop manager for model weight files (Hugging Face-style layout).

## What it does
- Scans a models root directory recursively (default: current working directory).
- Expects layout like: `Models/Author/ModelName/<weight files...>` (also supports nested quantization subfolders).
- Shows one row per weight record (a quantization/variant). Sharded weights are grouped (first shard is the main file name).
- Columns: Author, Model, Weight File, Size, Modality, MoE, Likes, Downloads, Age (days), Summary.
- Auto-fetches Hugging Face metadata on startup (likes/downloads/age/modality/MoE/summary). Missing data stays empty.
- Summary is auto-filled once and can be edited by double-click; manual edits are preserved.
- Click Author/Model to open Hugging Face pages. Double-click Weight File to reveal it in the file manager.
- Status bar shows total records/models/total size. Total size counts shared support files per quantization record (so total may exceed disk usage).

## Run
```bash
python main.py
```

Requirements: Python 3.10+ and PyQt6 (`pip install PyQt6`).

## Settings
- Model root directory can be changed from the toolbar/menu (persisted in app config).
- Data/cache is stored under the platform app config directory (`%APPDATA%/MWFmanager` on Windows).

## Notes
- Hugging Face fetch uses the public API (no token). Network failures are non-fatal.
- Size calculation: record size = weight/shard payload + shared non-weight support files in the same model folder.
