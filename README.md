# MWFmanager (Model Weights File Manager)

> **中文文档：[中文](readme_cn.md)** | English

[![Build & Release](https://github.com/microskynet/MWFmanager/actions/workflows/release.yml/badge.svg)](https://github.com/microskynet/MWFmanager/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20%7C%20Linux-blue)](README.md)

A cross-platform desktop tool for managing local model weight files in a Hugging Face-style directory layout. It scans your models, groups quantized variants, and fetches Hugging Face metadata into a sortable table.

![MWFmanager screenshot](docs/Shot.png)

## Features

| Column | Description |
| --- | --- |
| Author | Click to open the author's Hugging Face page |
| Model | Click to open the model page on Hugging Face |
| Weight File | Main weight file name (first shard for split files); hover to see full local path, double-click to reveal in file manager |
| Architecture | Inferred from local filenames / `config.json` and Hugging Face `config.architectures`; unknown stays empty |
| Params | Inferred from model/weight names (e.g. `8B`, `0.6B`, `8x7B`) or HF config; right-aligned and numerically sortable |
| Quantization | Extracted from local filenames (e.g. `Q4_K_M`, `IQ4_XS`, `Q8_0`, `BF16`, `AWQ`) |
| Size | Local size = this weight/shard payload + shared support files in the same model folder; support files are counted per quantization record. Right-aligned and sortable by bytes |
| Modality | Icon badge in its own column (text/image/audio/video/multimodal), inferred from Hugging Face metadata |
| MoE | Mixture-of-Experts detected from config/tags (Yes/No/Unknown) |
| Likes / Downloads | Fetched live from Hugging Face API |
| Age (days) | Days since the model repo was created on Hugging Face |
| Summary | Auto-filled on first fetch (from README/metadata), then editable by double-click; manual edits are preserved |

- **Scanning**: Recursively scans the selected models root (default: current working directory). Expected layout: `ModelsRoot/Author/ModelName/...` (nested quantization subfolders are supported).
- **Record rule**: One row per weight record (quantization/variant). Sharded weights are grouped (e.g. `*-00001-of-00003.safetensors`) and shown as the first shard name.
- **Size rule**: Each record includes its own weight payload plus shared non-weight support files in the same model folder (config/tokenizer/preprocessor/etc.). Shared support files are intentionally counted per quantization record, so the total can be larger than actual disk usage.
- **Metadata refresh**: Auto-fetches Hugging Face metadata once on startup and can be refreshed manually. Network failures are non-fatal; missing fields stay empty.
- **UX**: Search/filter, adjustable column widths, sortable columns, right-aligned numeric/stat columns (Params, Size, Likes, Downloads, Age), icon-style Modality column, default ordering keeps the same model variants adjacent (author -> model -> size desc), dark/light theme, Chinese/English UI.
- **Model root setting**: Change the models folder from the toolbar/menu; the choice is persisted.

## Downloads

Pre-built binaries are published on the [Releases](https://github.com/microskynet/MWFmanager/releases) page (built by GitHub Actions when a `v*` tag is pushed):

| Platform | Asset | Notes |
| --- | --- | --- |
| Windows (x86_64) | `MWFmanager-windows.exe` (also `.tar.gz`) | Windowed build with embedded icon. SmartScreen may warn about unsigned executable. |
| macOS (x86_64) | `MWFmanager-macos` (also `.tar.gz`) | Built on `macos-15-intel`; runs on Apple Silicon via Rosetta 2. Gatekeeper may require `xattr -d com.apple.quarantine`. |
| Linux (x86_64) | `MWFmanager-linux` (also `.tar.gz`) | Run in a desktop session; install Qt/XCB runtime packages if missing. |

## Run from source

Requirements: Python 3.10+.

```bash
pip install PyQt6
python main.py
```

Place the program in your `Models/` root directory, or set the model root from the menu.

## Build

```bash
pip install PyQt6 pyinstaller
python make_icon.py
pyinstaller --noconfirm --onefile --windowed --icon icon.ico --name MWFmanager main.py
```

## Data storage

Settings/cache are stored in the platform app config directory (Windows: `%APPDATA%\MWFmanager\data.json`). It stores model-root setting, UI settings, cached Hugging Face metadata, and manually edited summaries.

## License

Released under the [MIT License](LICENSE).

---

**[中文文档](readme_cn.md)** | English
