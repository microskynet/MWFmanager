# MWFmanager（模型权重文件管理器）

> **中文** | [English](README.md)

[![Build & Release](https://github.com/microskynet/MWFmanager/actions/workflows/release.yml/badge.svg)](https://github.com/microskynet/MWFmanager/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS%20%7C%20Linux-blue)](README.md)

一个跨平台桌面工具，用于管理本地 Hugging Face 风格目录中的模型权重文件。它会扫描本地模型、按量化/分片归并记录，并自动拉取 Hugging Face 元数据，展示在可排序表格中。

![MWFmanager 截图](docs/Shot.png)

## 功能

| 列 | 说明 |
| --- | --- |
| 作者 | 可点击，打开该作者的 Hugging Face 主页 |
| 模型 | 可点击，打开该模型的 Hugging Face 页面 |
| 权重文件 | 主权重文件名（分片模型取第一个分片的完整文件名）；鼠标悬停显示本地完整路径，双击可在文件管理器中定位文件 |
| 架构 | 从本地文件名 / `config.json` 及 Hugging Face `config.architectures` 推断，未知留空 |
| 参数量 | 从模型/权重文件名推断（如 `8B`、`0.6B`、`8x7B`）或 HF 配置获取；右对齐，按数值排序 |
| 量化规格 | 从本地文件名提取（如 `Q4_K_M`、`IQ4_XS`、`Q8_0`、`BF16`、`AWQ`） |
| 大小 | 本地统计 = 该权重/分片载荷 + 同模型目录下的配套依赖文件；配套依赖文件会按每个量化版本重复计入。右对齐，按字节数排序 |
| 模态 | 独立列中以彩色图标徽章展示（文本/图像/音频/视频/多模态），根据 Hugging Face 元数据推断 |
| MoE | 根据 config/tags 检测是否为混合专家架构（是/否/未知） |
| 点赞 / 下载 | 启动时从 Hugging Face API 自动拉取 |
| 发布天数 | 模型仓库在 Hugging Face 创建至今的天数 |
| 简介 | 首次自动填充（优先 README/元数据摘要），双击可编辑；手动编辑内容会保留，不会被自动刷新覆盖 |

- **扫描**：递归扫描所选模型根目录（默认当前运行目录）。推荐结构：`模型根目录/作者/模型名称/...`（支持量化子目录嵌套）。
- **记录规则**：一条量化/变体对应一行记录。分片权重会自动归并（例如 `*-00001-of-00003.safetensors`），主文件名显示第一个分片。
- **大小口径**：每条记录大小 = 本记录权重/分片字节 + 同模型目录下非权重配套文件字节。配套文件会在不同量化版本中重复计入，因此总和可能大于磁盘实际占用。
- **元数据刷新**：启动后自动拉取一次 Hugging Face 元数据，也可手动刷新。网络失败不影响本地扫描；缺失字段留空。
- **体验**：搜索过滤、列宽可调整、列可排序、统计数据列（参数量/大小/点赞/下载/发布天数）右对齐、模态列图标徽章展示、默认排序让同一模型的不同量化版本相邻（作者 -> 模型 -> 大小降序）、深浅主题、中英文界面。
- **模型目录设置**：可在工具栏/菜单中打开或更改模型根目录，设置会保存。

## 下载

预编译版本可在 [Releases](https://github.com/microskynet/MWFmanager/releases) 页面获取（推送 `v*` 标签后由 GitHub Actions 自动构建）：

| 平台 | 文件 | 说明 |
| --- | --- | --- |
| Windows (x86_64) | `MWFmanager-windows.exe`（同时提供 `.tar.gz`） | 带图标的窗口程序；未签名 exe 可能触发 SmartScreen 提示 |
| macOS (x86_64) | `MWFmanager-macos`（同时提供 `.tar.gz`） | 在 `macos-15-intel` 构建；Apple Silicon 可通过 Rosetta 2 运行；若被 Gatekeeper 拦截可执行 `xattr -d com.apple.quarantine` |
| Linux (x86_64) | `MWFmanager-linux`（同时提供 `.tar.gz`） | 需在桌面环境运行；缺少 Qt/XCB 运行库时请安装发行版对应包 |

## 从源码运行

环境要求：Python 3.10+。

```bash
pip install PyQt6
python main.py
```

建议把程序放在 `Models/` 根目录运行，或在菜单中手动设置模型目录。

## 构建

```bash
pip install PyQt6 pyinstaller
python make_icon.py
pyinstaller --noconfirm --onefile --windowed --icon icon.ico --name MWFmanager main.py
```

## 数据存储

设置与缓存保存在系统应用配置目录（Windows：`%APPDATA%\MWFmanager\data.json`），包含模型目录设置、界面设置、Hugging Face 元数据缓存和手动编辑的简介。

## 许可证

本项目采用 [MIT License](LICENSE) 开源，可自由使用、修改和分发。

---

**中文** | [English](README.md)
