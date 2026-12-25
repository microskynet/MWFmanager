"""Interface localization (Simplified Chinese / English)."""
from __future__ import annotations

import locale
from typing import Any, Callable

from PyQt6.QtCore import QLocale, QObject, pyqtSignal

LANGS = ("zh", "en")
DEFAULT_LANG = "zh"

STRINGS: dict[str, dict[str, str]] = {
    "zh": {
        "app_title": "MWFmanager · 模型权重文件管理器",
        "app_error": "程序出错",
        "ok": "确定",
        "cancel": "取消",
        "close": "关闭",
        "yes": "是",
        "no": "否",
        "unknown": "未知",
        "moe_yes": "是",
        "moe_no": "否",
        "columns": "作者|模型|权重文件|架构|参数量|量化规格|大小|模态|MoE|点赞|下载|发布天数|简介",
        "csv_headers": "作者|模型|权重文件|本地路径|架构|参数量|量化规格|大小(字节)|大小|模态|MoE|点赞|下载|发布天数|简介|HuggingFace链接",

        "act_rescan": "重新扫描",
        "tip_rescan": "重新扫描模型目录 (F5)",
        "act_refresh_hf": "刷新元数据",
        "tip_refresh_hf": "从 Hugging Face 拉取元数据 (Ctrl+F5)",
        "act_open_root": "模型目录",
        "tip_open_root": "打开或更改模型根目录",
        "act_theme": "主题",
        "tip_theme": "切换深色 / 浅色主题",
        "act_lang": "🌐 中 / EN",
        "tip_lang": "切换界面语言：中文 / English",
        "more_btn": "更多",
        "search_placeholder": "搜索 作者 / 模型 / 文件名 / 简介…",

        "menu_open_root": "打开模型目录…",
        "menu_change_root": "更改模型目录…",
        "menu_export_csv": "导出 CSV…",
        "menu_open_data_dir": "打开数据目录…",
        "menu_logs": "日志…",
        "menu_about": "关于",

        "status_ready": "就绪",
        "status_scanning": "正在扫描模型目录…",
        "status_scan_done": "扫描完成：{records} 条记录，{models} 个模型，{authors} 位作者 · 总大小 {total}（配套文件按量化版本重复计入）",
        "status_fetching": "正在从 Hugging Face 拉取元数据 ({done}/{total})：{name}",
        "status_fetch_done": "元数据刷新完成 · {ok} 成功 / {fail} 失败",
        "status_saved_note": "已保存简介：{name}",
        "status_opened": "已打开：{path}",
        "status_root_changed": "模型目录已更改为：{path}",
        "status_total": "共 {records} 条记录 | {models} 个模型 | 总大小 {total}",

        "dlg_root_title": "模型目录",
        "dlg_root_intro": "模型权重根目录（按 Models/作者/模型名称/... 结构扫描）：",
        "btn_browse": "浏览…",
        "btn_change": "更改目录",
        "tip_change_root": "使用上方目录作为模型根目录并重新扫描",
        "root_same": "点“确定”打开该目录；修改路径或点“浏览…”后可更改目录。",
        "root_changed": "点“更改目录”保存并重新扫描；点“确定”仅打开该目录。",
        "root_invalid": "请输入有效的绝对目录路径。",
        "root_not_exist": "目录不存在：{path}",
        "dlg_pick_root": "选择模型根目录",

        "log_title": "日志",
        "log_empty": "暂无日志。",

        "about_title": "关于 MWFmanager",
        "about_text": (
            "<b>MWFmanager v1.0.0</b><br>"
            "本地模型权重文件管理器（Model Weights File Manager）<br><br>"
            "用于扫描和管理本地 Hugging Face 风格模型目录，"
            "按量化/分片归并记录，并自动拉取 Hugging Face 元数据。<br><br>"
            "• 点击作者/模型打开 Hugging Face 页面<br>"
            "• 双击权重文件在文件管理器中定位文件<br>"
            "• 双击简介可编辑（手动编辑不会被自动覆盖）<br>"
            "• 支持中英文界面、深浅主题、列宽调整与排序<br>"
            "• 总大小按每条量化记录重复计入配套依赖文件<br><br>"
            "作者：<a href=\"https://github.com/microskynet\">microskynet</a><br>"
            "仓库：<a href=\"https://github.com/microskynet/MWFmanager\">github.com/microskynet/MWFmanager</a><br>"
            "许可证：<a href=\"https://github.com/microskynet/MWFmanager/blob/main/LICENSE\">MIT License</a>"
        ),

        "err_open": "无法打开：{target}",
        "err_scan": "扫描失败：{detail}",
        "err_fetch": "拉取失败：{detail}",
        "err_save": "保存失败：{detail}",

        "confirm_change_root": "将模型目录更改为：\n{path}\n\n更改后将立即重新扫描。",
        "dlg_change_root": "更改模型目录",

        "note_placeholder": "双击编辑简介（建议 200 字以内）",
        "size_tip": "该记录大小 = 此量化/权重文件(含分片) + 同模型配套文件；配套文件在各量化版本中重复计入",
        "link_author_tip": "打开作者主页：{url}",
        "link_model_tip": "打开模型页面：{url}",
        "file_tip": "本地路径：{path}\n双击打开所在目录",
        "fetching": "拉取中…",
        "col_author": "作者",
        "col_model": "模型",
        "col_file": "权重文件",
        "col_size": "大小",
        "col_modality": "模态",
        "col_moe": "MoE",
        "col_likes": "点赞",
        "col_downloads": "下载",
        "col_age": "发布天数",
        "col_summary": "简介",
    },
    "en": {
        "app_title": "MWFmanager · Model Weights File Manager",
        "app_error": "Application Error",
        "ok": "OK",
        "cancel": "Cancel",
        "close": "Close",
        "yes": "Yes",
        "no": "No",
        "unknown": "Unknown",
        "moe_yes": "Yes",
        "moe_no": "No",
        "columns": "Author|Model|Weight File|Architecture|Params|Quantization|Size|Modality|MoE|Likes|Downloads|Age (days)|Summary",
        "csv_headers": "Author|Model|Weight File|Local Path|Architecture|Params|Quantization|Size (bytes)|Size|Modality|MoE|Likes|Downloads|Age (days)|Summary|HuggingFace URL",

        "act_rescan": "Rescan",
        "tip_rescan": "Rescan the models directory (F5)",
        "act_refresh_hf": "Refresh Metadata",
        "tip_refresh_hf": "Fetch metadata from Hugging Face (Ctrl+F5)",
        "act_open_root": "Models Folder",
        "tip_open_root": "Open or change the models root directory",
        "act_theme": "Theme",
        "tip_theme": "Toggle dark / light theme",
        "act_lang": "🌐 中 / EN",
        "tip_lang": "Switch interface language: 中文 / English",
        "more_btn": "More",
        "search_placeholder": "Search author / model / file / summary…",

        "menu_open_root": "Open Models Folder…",
        "menu_change_root": "Change Models Folder…",
        "menu_export_csv": "Export CSV…",
        "menu_open_data_dir": "Open Data Directory…",
        "menu_logs": "Logs…",
        "menu_about": "About",

        "status_ready": "Ready",
        "status_scanning": "Scanning models directory…",
        "status_scan_done": "Scan complete: {records} records, {models} models, {authors} authors · Total {total} (shared files counted per quantization)",
        "status_fetching": "Fetching Hugging Face metadata ({done}/{total}): {name}",
        "status_fetch_done": "Metadata refresh done · {ok} ok / {fail} failed",
        "status_saved_note": "Saved summary: {name}",
        "status_opened": "Opened: {path}",
        "status_root_changed": "Models folder changed to: {path}",
        "status_total": "{records} records | {models} models | Total {total}",

        "dlg_root_title": "Models Folder",
        "dlg_root_intro": "Models root directory (scanned as Models/author/model/...):",
        "btn_browse": "Browse…",
        "btn_change": "Change Folder",
        "tip_change_root": "Use the folder above as models root and rescan",
        "root_same": "Click \"OK\" to open this folder; edit the path or Browse to change it.",
        "root_changed": "Click \"Change Folder\" to save and rescan; \"OK\" only opens the folder.",
        "root_invalid": "Please enter a valid absolute directory path.",
        "root_not_exist": "Directory does not exist: {path}",
        "dlg_pick_root": "Choose Models Root Folder",

        "log_title": "Logs",
        "log_empty": "No log entries yet.",

        "about_title": "About MWFmanager",
        "about_text": (
            "<b>MWFmanager v1.0.0</b><br>"
            "Local Model Weights File Manager<br><br>"
            "Scan and manage local Hugging Face-style model folders, group quantized/sharded "
            "weights, and fetch Hugging Face metadata automatically.<br><br>"
            "• Click author/model to open the Hugging Face page<br>"
            "• Double-click a weight file to reveal it in the file manager<br>"
            "• Double-click summary to edit (manual edits are preserved)<br>"
            "• Chinese/English UI, dark/light theme, adjustable sortable columns<br>"
            "• Total size counts shared support files per quantization record<br><br>"
            "Author: <a href=\"https://github.com/microskynet\">microskynet</a><br>"
            "Repository: <a href=\"https://github.com/microskynet/MWFmanager\">github.com/microskynet/MWFmanager</a><br>"
            "License: <a href=\"https://github.com/microskynet/MWFmanager/blob/main/LICENSE\">MIT License</a>"
        ),

        "err_open": "Could not open: {target}",
        "err_scan": "Scan failed: {detail}",
        "err_fetch": "Fetch failed: {detail}",
        "err_save": "Save failed: {detail}",

        "confirm_change_root": "Change models folder to:\n{path}\n\nA rescan will run immediately.",
        "dlg_change_root": "Change Models Folder",

        "note_placeholder": "Double-click to edit summary (recommended <= 200 chars)",
        "size_tip": "Record size = this quant/weight file (incl. shards) + shared model support files; support files are counted per quantization record",
        "link_author_tip": "Open author page: {url}",
        "link_model_tip": "Open model page: {url}",
        "file_tip": "Local path: {path}\nDouble-click to reveal in file manager",
        "fetching": "Fetching…",
        "col_author": "Author",
        "col_model": "Model",
        "col_file": "Weight File",
        "col_size": "Size",
        "col_modality": "Modality",
        "col_moe": "MoE",
        "col_likes": "Likes",
        "col_downloads": "Downloads",
        "col_age": "Age (days)",
        "col_summary": "Summary",
    },
}


class _LanguageNotifier(QObject):
    changed = pyqtSignal(str)


_notifier = _LanguageNotifier()
_lang = DEFAULT_LANG


def system_language() -> str:
    try:
        return "zh" if QLocale.system().language() == QLocale.Language.Chinese else "en"
    except Exception:  # noqa: BLE001
        loc = locale.getlocale()[0] or ""
        return "zh" if loc.lower().startswith("zh") else "en"


def language() -> str:
    return _lang


def set_language(lang: str, notify: bool = True) -> None:
    global _lang
    lang = lang if lang in LANGS else DEFAULT_LANG
    if _lang == lang:
        return
    _lang = lang
    if notify:
        _notifier.changed.emit(lang)


def on_language_changed(callback: Callable[[str], None]) -> None:
    _notifier.changed.connect(callback)


def t(key: str, **kwargs: Any) -> str:
    text = STRINGS.get(_lang, {}).get(key)
    if text is None:
        text = STRINGS[DEFAULT_LANG].get(key, key)
    return text.format(**kwargs) if kwargs else text


def t_list(key: str) -> list[str]:
    return t(key).split("|")
