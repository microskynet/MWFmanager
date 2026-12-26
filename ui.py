"""Main window for MWFmanager."""
from __future__ import annotations

import csv
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from PyQt6.QtCore import QObject, QPointF, QRect, QThread, Qt, QUrl, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QBrush, QColor, QDesktopServices, QFont, QKeySequence, QPainter, QPen
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QDialog, QDialogButtonBox, QFileDialog,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QProgressBar, QPushButton, QStatusBar, QStyle,
    QStyledItemDelegate, QStyleOptionViewItem, QTableWidget, QTableWidgetItem,
    QTextBrowser, QToolBar, QToolButton, QVBoxLayout, QWidget,
)

import i18n
from i18n import t, t_list
from scanner import scan_models
from storage import Store

DARK_QSS = """
QWidget { background: #1e2024; color: #e4e6eb; font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif; font-size: 9pt; }
QMainWindow, QDialog { background: #1e2024; }
QToolBar { background: #25272d; border: 0; border-bottom: 1px solid #363941; spacing: 6px; padding: 6px 8px; }
QToolButton { background: #2f323a; border: 1px solid #3c404a; border-radius: 4px; padding: 5px 10px; color: #e4e6eb; }
QToolButton:hover { background: #3b3f4a; border-color: #5574a8; }
QLineEdit, QPlainTextEdit, QTextBrowser { background: #292c33; border: 1px solid #3c404a; border-radius: 4px; padding: 5px 8px; color: #e4e6eb; selection-background-color: #3d63a3; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: #4c8bf5; }
QPushButton { background: #34435e; border: 1px solid #4a6088; border-radius: 4px; padding: 6px 14px; color: #eaf0fb; }
QPushButton:hover { background: #40547a; }
QTableWidget { background: #222429; alternate-background-color: #262930; border: 0; gridline-color: #30333b; selection-background-color: #354f78; selection-color: #ffffff; outline: 0; }
QHeaderView::section { background: #2b2e35; color: #b8bec9; border: 0; border-right: 1px solid #383c45; border-bottom: 1px solid #383c45; padding: 7px 8px; font-weight: 600; }
QHeaderView::section:hover { background: #353942; }
QTableWidget::item { padding: 4px 8px; border-bottom: 1px solid #2c2f36; }
QStatusBar { background: #25272d; border-top: 1px solid #363941; color: #a8b0bc; }
QMenu { background: #2b2e35; border: 1px solid #424651; padding: 4px; }
QMenu::item { padding: 6px 22px; border-radius: 3px; }
QMenu::item:selected { background: #3b5b8c; }
QProgressBar { background: #2a2d34; border: 0; height: 4px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #4c8bf5; }
"""
LIGHT_QSS = """
QWidget { background: #f5f6f8; color: #23262c; font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif; font-size: 9pt; }
QMainWindow, QDialog { background: #f5f6f8; }
QToolBar { background: #ffffff; border: 0; border-bottom: 1px solid #dfe2e8; spacing: 6px; padding: 6px 8px; }
QToolButton { background: #f0f2f6; border: 1px solid #d8dce4; border-radius: 4px; padding: 5px 10px; color: #23262c; }
QToolButton:hover { background: #e5eaf3; border-color: #8fb0e6; }
QLineEdit, QPlainTextEdit, QTextBrowser { background: #ffffff; border: 1px solid #d4d9e2; border-radius: 4px; padding: 5px 8px; color: #23262c; selection-background-color: #b9d2fb; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: #2b6cd4; }
QPushButton { background: #e9eef7; border: 1px solid #c6d4ea; border-radius: 4px; padding: 6px 14px; color: #1e3d70; }
QPushButton:hover { background: #dce6f6; }
QTableWidget { background: #ffffff; alternate-background-color: #f7f9fc; border: 0; gridline-color: #e6e9ef; selection-background-color: #d4e4fc; selection-color: #162944; outline: 0; }
QHeaderView::section { background: #eef0f4; color: #4c5462; border: 0; border-right: 1px solid #dfe2e8; border-bottom: 1px solid #dfe2e8; padding: 7px 8px; font-weight: 600; }
QHeaderView::section:hover { background: #e4e8f0; }
QTableWidget::item { padding: 4px 8px; border-bottom: 1px solid #edf0f4; }
QStatusBar { background: #ffffff; border-top: 1px solid #dfe2e8; color: #606875; }
QMenu { background: #ffffff; border: 1px solid #d4d9e2; padding: 4px; }
QMenu::item { padding: 6px 22px; border-radius: 3px; }
QMenu::item:selected { background: #d4e4fc; }
QProgressBar { background: #e8ecf3; border: 0; height: 4px; text-align: center; color: transparent; }
QProgressBar::chunk { background: #2b6cd4; }
"""


def human_size(n: int | float) -> str:
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            if unit in ("B", "KB"):
                return f"{int(n)} {unit}"
            return f"{n:.2f} {unit}"
        n /= 1024
    return f"{n:.2f} TB"


def reveal_in_file_manager(path: str) -> bool:
    p = Path(path)
    if sys.platform == "win32":
        if p.exists():
            subprocess.Popen(["explorer", "/select,", str(p)])
        elif p.parent.exists():
            subprocess.Popen(["explorer", str(p.parent)])
        else:
            return False
        return True
    if sys.platform == "darwin":
        target = str(p) if p.exists() else str(p.parent)
        if not Path(target).exists():
            return False
        subprocess.Popen(["open", "-R", str(p)] if p.exists() else ["open", target])
        return True
    target = p.parent if p.parent.exists() else p
    if not target.exists():
        return False
    try:
        subprocess.Popen(["xdg-open", str(target)])
        return True
    except Exception:
        return False


def open_path(path: str) -> bool:
    p = Path(path)
    if not p.exists():
        return False
    if sys.platform == "win32":
        os.startfile(str(p))  # type: ignore[attr-defined]
        return True
    if sys.platform == "darwin":
        subprocess.Popen(["open", str(p)])
        return True
    subprocess.Popen(["xdg-open", str(p)])
    return True

class ScanWorker(QObject):
    finished = pyqtSignal(list, dict)
    failed = pyqtSignal(str)

    def __init__(self, root: str) -> None:
        super().__init__()
        self.root = root

    @pyqtSlot()
    def run(self) -> None:
        try:
            records, stats = scan_models(Path(self.root))
            self.finished.emit(records, stats)
        except Exception as exc:
            self.failed.emit(str(exc))



class SortItem(QTableWidgetItem):
    def __init__(self, text: str, sort_key: Any = None) -> None:
        super().__init__(text)
        self._sort_key = sort_key

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, SortItem) and self._sort_key is not None and other._sort_key is not None:
            try:
                return self._sort_key < other._sort_key
            except Exception:
                pass
        return super().__lt__(other)


class LinkDelegate(QStyledItemDelegate):
    def __init__(self, dark: bool = True) -> None:
        super().__init__()
        self.dark = dark

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text or ""
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        painter.save()
        painter.setPen(QColor("#6aa6ff") if self.dark else QColor("#1a5ec4"))
        rect = opt.rect.adjusted(8, 0, -8, 0)
        elided = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, rect.width())
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), elided)
        painter.restore()


MODALITY_COLORS = {
    "text": ("#4c8bf5", "#e8f1ff"),
    "image": ("#36a86a", "#e7f7ee"),
    "audio": ("#a371f7", "#f2ebff"),
    "video": ("#e3793b", "#fff0e7"),
    "multimodal": ("#c9922a", "#fff6e2"),
}


class ChipDelegate(QStyledItemDelegate):
    """Render cell text as a bordered chip (reference-style, like LM Studio)."""

    CHIP_COLORS = ("#c96a6a", "#6a9fc9", "#79b473", "#c9a25f", "#6aa6ff")

    def __init__(self, mono: bool = False, hash_color: bool = False) -> None:
        super().__init__()
        self.mono = mono
        self.hash_color = hash_color

    def _border_color(self, text: str) -> QColor:
        if not self.hash_color:
            return QColor("#8a8f98")
        idx = sum(ord(c) for c in text.lower()) % len(self.CHIP_COLORS)
        return QColor(self.CHIP_COLORS[idx])

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text or ""
        painter.save()
        rect = opt.rect
        if not text:
            painter.restore()
            return
        pad_x, pad_y = 5, 2
        fm = painter.fontMetrics()
        font = QFont(painter.font())
        if self.mono:
            font.setFamily("Consolas")
            font.setPointSizeF(max(7.0, font.pointSizeF() - 0.5))
            painter.setFont(font)
            fm = painter.fontMetrics()
        w = min(fm.horizontalAdvance(text) + pad_x * 2, rect.width() - 2)
        h = fm.height() + pad_y * 2
        chip = QRect(rect.x() + 1, rect.y() + (rect.height() - h) // 2, w, h)
        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(chip, option.palette.highlight())
        color = self._border_color(text)
        painter.setPen(color)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(chip, 3, 3)
        painter.setPen(option.palette.highlightedText().color()
                       if option.state & QStyle.StateFlag.State_Selected
                       else option.palette.text().color())
        painter.drawText(chip.adjusted(pad_x, 0, -pad_x, 0),
                        int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), text)
        painter.restore()


class ModalityDelegate(QStyledItemDelegate):
    """Render modality as a colored icon badge in its own column."""

    def __init__(self, dark: bool = True) -> None:
        super().__init__()
        self.dark = dark

    def _draw_icon(self, painter: QPainter, kind: str, rect: Any, color: QColor) -> None:
        x, y, w, h = int(rect.x()), int(rect.y()), int(rect.width()), int(rect.height())
        pen = QPen(color, 1.4)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if kind == "image":
            painter.drawRoundedRect(x + 1, y + 2, max(2, w - 2), max(2, h - 4), 2, 2)
            painter.drawEllipse(x + 4, y + 4, 3, 3)
            painter.drawLine(x + 2, y + h - 3, x + int(w * 0.45), y + int(h * 0.55))
            painter.drawLine(x + int(w * 0.45), y + int(h * 0.55), x + int(w * 0.68), y + h - 3)
            painter.drawLine(x + int(w * 0.55), y + h - 3, x + w - 2, y + int(h * 0.45))
        elif kind == "audio":
            painter.drawLine(x + 2, y + int(h * 0.42), x + 5, y + int(h * 0.42))
            painter.drawLine(x + 5, y + int(h * 0.42), x + 8, y + 2)
            painter.drawLine(x + 8, y + 2, x + 8, y + h - 2)
            painter.drawLine(x + 8, y + h - 2, x + 5, y + int(h * 0.72))
            painter.drawLine(x + 5, y + int(h * 0.72), x + 2, y + int(h * 0.72))
            painter.drawLine(x + 2, y + int(h * 0.42), x + 2, y + int(h * 0.72))
            painter.setPen(QPen(color, 1.1))
            painter.drawArc(x + 9, y + 3, 6, max(2, h - 6), -60 * 16, 120 * 16)
        elif kind == "video":
            painter.drawRoundedRect(x + 1, y + 2, max(2, w - 2), max(2, h - 4), 2, 2)
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon([
                QPointF(x + w * 0.42, y + h * 0.34),
                QPointF(x + w * 0.42, y + h * 0.66),
                QPointF(x + w * 0.68, y + h * 0.50),
            ])
        elif kind == "multimodal":
            painter.drawEllipse(x + 1, y + 3, 9, 9)
            painter.drawEllipse(x + 7, y + 3, 9, 9)
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(x + 6, y + 7, 5, 5)
        else:  # text
            painter.drawRoundedRect(x + 2, y + 1, max(2, w - 4), max(2, h - 2), 2, 2)
            painter.setPen(QPen(color, 1.1))
            for ly in (0.34, 0.52, 0.70):
                yy = y + int(h * ly)
                painter.drawLine(x + 5, yy, x + w - 5, yy)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        style = opt.widget.style() if opt.widget else QApplication.style()
        opt.text = ""
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        raw = str(index.data(Qt.ItemDataRole.UserRole) or "").lower()
        if raw not in MODALITY_COLORS:
            return
        accent, tint = MODALITY_COLORS[raw]
        fg = QColor(accent) if self.dark else QColor(accent).darker(120)
        bg = QColor("#2b313d") if self.dark else QColor(tint)
        if opt.state & QStyle.StateFlag.State_Selected:
            bg = QColor(accent).lighter(130) if self.dark else QColor(accent).lighter(175)

        # compact icon chip, like the reference style
        side = 18
        cx = opt.rect.x() + 8
        cy = opt.rect.y() + (opt.rect.height() - side) // 2
        r = QRect(cx, cy, side, side)
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(r, 4, 4)
        icon_rect = QRect(cx + 3, cy + 3, side - 6, side - 6)
        self._draw_icon(painter, raw, icon_rect, fg)
        label = self._label(raw)
        fm = painter.fontMetrics()
        lx = cx + side + 6
        ly = opt.rect.y() + (opt.rect.height() - fm.height()) // 2
        label_rect = QRect(lx, ly, opt.rect.right() - lx - 4, fm.height())
        painter.setPen(fg)
        painter.drawText(label_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), label)
        painter.restore()

    @staticmethod
    def _label(raw: str) -> str:
        zh = i18n.language() == "zh"
        return {
            "text": "文本" if zh else "Text",
            "image": "图像" if zh else "Image",
            "audio": "音频" if zh else "Audio",
            "video": "视频" if zh else "Video",
            "multimodal": "多模态" if zh else "Multi",
        }.get(raw, raw)


class SummaryDelegate(QStyledItemDelegate):
    def createEditor(self, parent: QWidget, option: QStyleOptionViewItem, index: Any) -> QWidget:
        editor = QLineEdit(parent)
        editor.setMaxLength(400)
        editor.setPlaceholderText(t("note_placeholder"))
        return editor


def human_params(v: float | None) -> str:
    if v is None:
        return ""
    if v >= 10:
        s = f"{v:.0f}" if abs(v - round(v)) < 0.05 else f"{v:.1f}"
    elif v >= 1:
        s = f"{v:.1f}".rstrip("0").rstrip(".")
        if abs(v - round(v)) < 0.05:
            s = f"{int(round(v))}"
    else:
        s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s + "B"


class MainWindow(QMainWindow):
    COL_AUTHOR = 0
    COL_MODEL = 1
    COL_FILE = 2
    COL_ARCH = 3
    COL_PARAMS = 4
    COL_QUANT = 5
    COL_SIZE = 6
    COL_MODALITY = 7
    COL_MOE = 8
    COL_LIKES = 9
    COL_DOWNLOADS = 10
    COL_AGE = 11
    COL_SUMMARY = 12
    RIGHT_COLS = (COL_PARAMS, COL_SIZE, COL_LIKES, COL_DOWNLOADS, COL_AGE)

    def __init__(self, store: Store, fetch_manager: Any) -> None:
        super().__init__()
        self.store = store
        self.fetch_manager = fetch_manager
        self.records: list[dict[str, Any]] = []
        self.repo_cache: dict[str, dict[str, Any]] = {}
        self.search_text = ""
        self._logs: list[str] = []
        self._busy_fetch = False
        self._busy_scan = False
        self._scan_thread: QThread | None = None
        self._scan_worker: ScanWorker | None = None
        self._pending_fetch_after_scan = False

        self.setWindowTitle(t("app_title"))
        self.resize(1500, 780)
        self.setMinimumSize(1000, 560)

        self._build_ui()
        self._apply_theme(self.store.settings("theme", "dark"))
        self._wire_fetch()

        i18n.on_language_changed(self._retranslate)
        self._load_cached_repo_meta()
        self.rescan(start_fetch=True)

    def _build_ui(self) -> None:
        tb = QToolBar()
        tb.setMovable(False)
        self.addToolBar(tb)
        self.toolbar = tb

        def add_action(text: str, tip: str, shortcut: str, cb: Any) -> QAction:
            act = QAction(text, self)
            act.setToolTip(tip)
            if shortcut:
                act.setShortcut(QKeySequence(shortcut))
            act.triggered.connect(cb)
            tb.addAction(act)
            return act

        self.act_rescan = add_action(t("act_rescan"), t("tip_rescan"), "F5", lambda: self.rescan(start_fetch=True))
        self.act_refresh = add_action(t("act_refresh_hf"), t("tip_refresh_hf"), "Ctrl+F5", self.refresh_metadata)
        self.act_root = add_action(t("act_open_root"), t("tip_open_root"), "", self.open_root_folder)
        tb.addSeparator()

        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText(t("search_placeholder"))
        self.search_box.setClearButtonEnabled(True)
        self.search_box.setFixedWidth(320)
        self.search_box.textChanged.connect(self._on_search)
        tb.addWidget(self.search_box)

        self.act_theme = add_action(t("act_theme"), t("tip_theme"), "", self.toggle_theme)
        self.act_lang = QAction(t("act_lang"), self)
        self.act_lang.setToolTip(t("tip_lang"))
        self.act_lang.triggered.connect(self.toggle_language)
        tb.addAction(self.act_lang)

        self.menu_btn = QToolButton()
        self.menu_btn.setText(t("more_btn"))
        self.menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.menu_btn)
        self.act_menu_open_root = menu.addAction(t("menu_open_root"), self.open_root_folder)
        self.act_menu_change_root = menu.addAction(t("menu_change_root"), self.change_root_dialog)
        menu.addSeparator()
        self.act_export_csv = menu.addAction(t("menu_export_csv"), self.export_csv)
        self.act_open_data = menu.addAction(t("menu_open_data_dir"), self.open_data_dir)
        menu.addSeparator()
        self.act_logs = menu.addAction(t("menu_logs"), self.show_logs)
        self.act_about = menu.addAction(t("menu_about"), self.show_about)
        self.menu_btn.setMenu(menu)
        tb.addWidget(self.menu_btn)

        self.table = QTableWidget(0, 13)
        self.table.setHorizontalHeaderLabels(t_list("columns"))
        self._align_numeric_headers()
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setShowGrid(False)
        self.table.setSortingEnabled(True)
        self.table.setWordWrap(False)
        self.table.setMouseTracking(True)

        self.link_delegate = LinkDelegate(dark=True)
        self.modality_delegate = ModalityDelegate(dark=True)
        self.summary_delegate = SummaryDelegate()
        self.arch_delegate = ChipDelegate()
        self.quant_delegate = ChipDelegate(mono=True)
        self.table.setItemDelegateForColumn(self.COL_AUTHOR, self.link_delegate)
        self.table.setItemDelegateForColumn(self.COL_MODEL, self.link_delegate)
        self.table.setItemDelegateForColumn(self.COL_MODALITY, self.modality_delegate)
        self.table.setItemDelegateForColumn(self.COL_ARCH, self.arch_delegate)
        self.table.setItemDelegateForColumn(self.COL_QUANT, self.quant_delegate)
        self.table.setItemDelegateForColumn(self.COL_SUMMARY, self.summary_delegate)

        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionsMovable(False)
        header.setMinimumSectionSize(60)
        widths = {
            self.COL_AUTHOR: 120,
            self.COL_MODEL: 190,
            self.COL_FILE: 230,
            self.COL_ARCH: 105,
            self.COL_PARAMS: 75,
            self.COL_QUANT: 100,
            self.COL_SIZE: 100,
            self.COL_MODALITY: 100,
            self.COL_MOE: 55,
            self.COL_LIKES: 80,
            self.COL_DOWNLOADS: 90,
            self.COL_AGE: 80,
            self.COL_SUMMARY: 200,
        }
        for col, w in widths.items():
            self.table.setColumnWidth(col, w)

        self.table.cellClicked.connect(self._on_cell_clicked)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellEntered.connect(self._on_cell_entered)

        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.table)
        self.setCentralWidget(central)

        sb = QStatusBar()
        self.setStatusBar(sb)
        self.status_label = QLabel(t("status_ready"))
        self.status_label.setMinimumWidth(200)
        sb.addWidget(self.status_label, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(180)
        self.progress.setVisible(False)
        sb.addPermanentWidget(self.progress)
        self.total_label = QLabel("")
        sb.addPermanentWidget(self.total_label)

    def _wire_fetch(self) -> None:
        self.fetch_manager.fetched.connect(self._on_repo_fetched)
        self.fetch_manager.failed.connect(self._on_repo_failed)
        self.fetch_manager.progress.connect(self._on_fetch_progress)
        self.fetch_manager.batch_done.connect(self._on_fetch_done)

    def _align_numeric_headers(self) -> None:
        for col in self.RIGHT_COLS:
            item = self.table.horizontalHeaderItem(col)
            if item is not None:
                item.setTextAlignment(int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter))

    def _apply_theme(self, theme: str) -> None:
        dark = theme != "light"
        QApplication.instance().setStyleSheet(DARK_QSS if dark else LIGHT_QSS)
        self.link_delegate.dark = dark
        self.modality_delegate.dark = dark
        self.store.set_setting("theme", "dark" if dark else "light")
        self.table.viewport().update()

    def toggle_theme(self) -> None:
        self._apply_theme("light" if self.store.settings("theme", "dark") == "dark" else "dark")

    def toggle_language(self) -> None:
        i18n.set_language("en" if i18n.language() == "zh" else "zh")
        self.store.set_setting("language", i18n.language())

    def _retranslate(self, _lang: str = "") -> None:
        self.setWindowTitle(t("app_title"))
        self.act_rescan.setText(t("act_rescan")); self.act_rescan.setToolTip(t("tip_rescan"))
        self.act_refresh.setText(t("act_refresh_hf")); self.act_refresh.setToolTip(t("tip_refresh_hf"))
        self.act_root.setText(t("act_open_root")); self.act_root.setToolTip(t("tip_open_root"))
        self.act_theme.setText(t("act_theme")); self.act_theme.setToolTip(t("tip_theme"))
        self.act_lang.setText(t("act_lang")); self.act_lang.setToolTip(t("tip_lang"))
        self.menu_btn.setText(t("more_btn"))
        self.search_box.setPlaceholderText(t("search_placeholder"))
        self.act_menu_open_root.setText(t("menu_open_root"))
        self.act_menu_change_root.setText(t("menu_change_root"))
        self.act_export_csv.setText(t("menu_export_csv"))
        self.act_open_data.setText(t("menu_open_data_dir"))
        self.act_logs.setText(t("menu_logs"))
        self.act_about.setText(t("menu_about"))
        self.table.setHorizontalHeaderLabels(t_list("columns"))
        self._align_numeric_headers()
        self._refresh_visible_texts()
        self._update_total_label()

    def _refresh_visible_texts(self) -> None:
        """Update localized cell texts/tooltips in place (avoid full rebuild on language switch)."""
        self.table.blockSignals(True)
        for row in range(self.table.rowCount()):
            a = self.table.item(row, self.COL_AUTHOR)
            m = self.table.item(row, self.COL_MODEL)
            f = self.table.item(row, self.COL_FILE)
            size = self.table.item(row, self.COL_SIZE)
            mod = self.table.item(row, self.COL_MODALITY)
            moe = self.table.item(row, self.COL_MOE)
            summ = self.table.item(row, self.COL_SUMMARY)
            if a:
                url = a.data(Qt.ItemDataRole.UserRole)
                if isinstance(url, str): a.setToolTip(t("link_author_tip", url=url))
            if m:
                url = m.data(Qt.ItemDataRole.UserRole)
                if isinstance(url, str): m.setToolTip(t("link_model_tip", url=url))
            if f:
                path = f.data(Qt.ItemDataRole.UserRole)
                if isinstance(path, str): f.setToolTip(t("file_tip", path=path))
            if size:
                size.setToolTip(t("size_tip"))
            if mod and isinstance(mod, SortItem):
                raw = str(mod.data(Qt.ItemDataRole.UserRole) or "")
                mod.setText(self._modality_display(raw))
                if raw:
                    mod.setToolTip(self._modality_display(raw))
            if moe and isinstance(moe, SortItem):
                raw = {2: "yes", 1: "no", 0: ""}.get(moe._sort_key, "")
                moe.setText(self._moe_display(raw))
            if summ:
                txt = summ.text() or ""
                summ.setToolTip(txt or t("note_placeholder"))
        self.table.blockSignals(False)
        self.table.viewport().update()

    def model_root(self) -> Path:
        configured = str(self.store.settings("model_root", "") or "").strip()
        if configured:
            p = Path(configured).expanduser()
            if p.is_absolute():
                return p
        return Path.cwd()

    def _load_cached_repo_meta(self) -> None:
        repos = self.store.data.get("repos", {})
        if isinstance(repos, dict):
            self.repo_cache = {k: v for k, v in repos.items() if isinstance(k, str) and isinstance(v, dict)}

    def rescan(self, start_fetch: bool = False) -> None:
        if self._busy_scan:
            return
        root = self.model_root()
        self._busy_scan = True
        self._pending_fetch_after_scan = start_fetch
        self.act_rescan.setEnabled(False)
        self.status_label.setText(t("status_scanning"))

        thread = QThread(self)
        worker = ScanWorker(str(root))
        worker.moveToThread(thread)
        self._scan_thread = thread
        self._scan_worker = worker
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_scan_finished)
        worker.failed.connect(self._on_scan_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._clear_scan_refs)
        thread.start()

    def _clear_scan_refs(self) -> None:
        self._scan_thread = None
        self._scan_worker = None

    def _on_scan_failed(self, message: str) -> None:
        self._busy_scan = False
        self.act_rescan.setEnabled(True)
        self._log(t("err_scan", detail=message))
        QMessageBox.warning(self, t("app_error"), t("err_scan", detail=message))
        self.status_label.setText(t("status_ready"))

    def _on_scan_finished(self, records: list, stats: dict) -> None:
        self._busy_scan = False
        self.act_rescan.setEnabled(True)
        valid_keys = set()
        for rec in records:
            key = rec["key"]
            valid_keys.add(key)
            meta = self.store.get_record_meta(key)
            rec["summary"] = meta.get("summary", "")
            rec["summary_manual"] = bool(meta.get("summary_manual", False))
            repo = self.repo_cache.get(rec["repo_id"], {})
            self._apply_repo_to_record(rec, repo, save=False)
        self.store.cleanup_records(valid_keys)
        self.records = records
        self._populate_table()
        total = human_size(int(stats.get("total_bytes", 0)))
        self.status_label.setText(t("status_scan_done", records=stats.get("records", 0), models=stats.get("models", 0), authors=stats.get("authors", 0), total=total))
        self._update_total_label()
        if self._pending_fetch_after_scan:
            self._pending_fetch_after_scan = False
            self.refresh_metadata(auto=True)

    def _apply_repo_to_record(self, rec: dict[str, Any], repo: dict[str, Any], save: bool = False) -> None:
        if not repo:
            return
        rec["likes"] = repo.get("likes")
        rec["downloads"] = repo.get("downloads")
        rec["age_days"] = repo.get("age_days")
        rec["modality"] = repo.get("modality", "") or rec.get("modality", "")
        rec["moe"] = repo.get("moe", "") or rec.get("moe", "")
        if not rec.get("architecture") and repo.get("architecture"):
            rec["architecture"] = repo["architecture"]
        if rec.get("params_b") is None and repo.get("params_b") is not None:
            rec["params_b"] = repo["params_b"]
        if not rec.get("summary_manual") and not (rec.get("summary") or "").strip():
            summary = repo.get("summary", "")
            if summary:
                rec["summary"] = summary
                if save:
                    self.store.set_record_meta(rec["key"], summary=summary, summary_manual=False)
        rec["hf_error"] = repo.get("error", "")

    def _visible_records(self) -> list[dict[str, Any]]:
        q = self.search_text.strip().lower()
        rows = list(self.records)
        if q:
            out = []
            for r in rows:
                hay = " ".join([
                    str(r.get("author", "")), str(r.get("model", "")), str(r.get("weight_file", "")),
                    str(r.get("architecture", "")), str(r.get("quant", "")),
                    human_params(r.get("params_b")),
                    str(r.get("summary", "")), str(r.get("modality", "")),
                ]).lower()
                if q in hay:
                    out.append(r)
            rows = out
        # Default: keep same model adjacent, larger files first within model.
        rows.sort(key=lambda r: (
            str(r.get("author", "")).lower(),
            str(r.get("model", "")).lower(),
            -int(r.get("total_bytes", 0) or 0),
            str(r.get("weight_file", "")).lower(),
        ))
        return rows

    def _populate_table(self) -> None:
        rows = self._visible_records()
        header = self.table.horizontalHeader()
        sort_col = header.sortIndicatorSection()
        sort_order = header.sortIndicatorOrder()
        had_sort = sort_col >= 0
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        for row, rec in enumerate(rows):
            self._set_row(row, rec)
        self.table.setSortingEnabled(True)
        if had_sort:
            self.table.sortItems(sort_col, sort_order)
        else:
            # Keep pre-sorted default (author -> model -> size desc within model)
            header.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.table.blockSignals(False)

    def _modality_display(self, v: str) -> str:
        m = (v or "").lower()
        if not m:
            return ""
        zh = i18n.language() == "zh"
        return {"text": "文本" if zh else "Text", "image": "图像" if zh else "Image", "audio": "音频" if zh else "Audio", "video": "视频" if zh else "Video", "multimodal": "多模态" if zh else "Multimodal"}.get(m, v)

    def _moe_display(self, v: str) -> str:
        m = (v or "").lower()
        if m == "yes":
            return t("moe_yes")
        if m == "no":
            return t("moe_no")
        return ""

    def _set_row(self, row: int, rec: dict[str, Any]) -> None:
        author = rec.get("author", "")
        model = rec.get("model", "")
        repo_id = rec.get("repo_id", f"{author}/{model}")

        a_item = SortItem(author, author.lower())
        a_item.setData(Qt.ItemDataRole.UserRole, f"https://huggingface.co/{author}")
        a_item.setToolTip(t("link_author_tip", url=f"https://huggingface.co/{author}"))

        m_item = SortItem(model, (author.lower(), model.lower()))
        m_item.setData(Qt.ItemDataRole.UserRole, f"https://huggingface.co/{repo_id}")
        m_item.setToolTip(t("link_model_tip", url=f"https://huggingface.co/{repo_id}"))

        wf = rec.get("weight_file", "")
        f_item = SortItem(wf, (author.lower(), model.lower(), wf.lower()))
        f_item.setData(Qt.ItemDataRole.UserRole, rec.get("main_file_path", ""))
        f_item.setToolTip(t("file_tip", path=rec.get("main_file_path", "")))

        arch = str(rec.get("architecture") or "")
        arch_item = SortItem(arch, arch.lower())
        params_b = rec.get("params_b")
        params_item = SortItem(human_params(params_b), -1 if params_b is None else float(params_b))
        quant = str(rec.get("quant") or "")
        quant_item = SortItem(quant, quant.lower())

        total = int(rec.get("total_bytes", 0) or 0)
        size_item = SortItem(human_size(total), total)
        size_item.setToolTip(t("size_tip"))

        mod = str(rec.get("modality") or "")
        mod_item = SortItem(self._modality_display(mod), mod)
        mod_item.setData(Qt.ItemDataRole.UserRole, mod)
        if mod:
            mod_item.setToolTip(self._modality_display(mod))
        moe = str(rec.get("moe") or "")
        moe_item = SortItem(self._moe_display(moe), {"yes": 2, "no": 1, "": 0}.get(moe, 0))

        likes = rec.get("likes")
        likes_item = SortItem("" if likes is None else f"{int(likes):,}", -1 if likes is None else int(likes))
        downloads = rec.get("downloads")
        dl_item = SortItem("" if downloads is None else f"{int(downloads):,}", -1 if downloads is None else int(downloads))
        age = rec.get("age_days")
        age_item = SortItem("" if age is None else str(int(age)), -1 if age is None else int(age))

        summary = str(rec.get("summary") or "")
        s_item = SortItem(summary, summary.lower())
        s_item.setToolTip(summary or t("note_placeholder"))
        s_item.setData(Qt.ItemDataRole.UserRole, rec.get("key"))

        items = [
            a_item, m_item, f_item,
            arch_item, params_item, quant_item,
            size_item, mod_item, moe_item,
            likes_item, dl_item, age_item, s_item,
        ]
        right_align = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        for col, item in enumerate(items):
            if col in self.RIGHT_COLS:
                item.setTextAlignment(right_align)
            flags = item.flags()
            if col == self.COL_SUMMARY:
                item.setFlags(flags | Qt.ItemFlag.ItemIsEditable)
            else:
                item.setFlags(flags & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, col, item)

    def _on_search(self, text: str) -> None:
        self.search_text = text
        self._populate_table()
        self._update_total_label()

    def _on_cell_entered(self, row: int, col: int) -> None:
        if col in (self.COL_AUTHOR, self.COL_MODEL):
            self.table.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.table.viewport().unsetCursor()

    def _on_cell_clicked(self, row: int, col: int) -> None:
        if col not in (self.COL_AUTHOR, self.COL_MODEL):
            return
        item = self.table.item(row, col)
        if not item:
            return
        url = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(url, str) and url:
            QDesktopServices.openUrl(QUrl(url))

    def _on_cell_double_clicked(self, row: int, col: int) -> None:
        if col != self.COL_FILE:
            return
        item = self.table.item(row, col)
        if not item:
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(path, str) and path:
            ok = reveal_in_file_manager(path)
            if ok:
                self.status_label.setText(t("status_opened", path=path))
            else:
                self._warn(t("err_open", target=path))

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() != self.COL_SUMMARY:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(key, str):
            row = item.row()
            path_item = self.table.item(row, self.COL_FILE)
            path = path_item.data(Qt.ItemDataRole.UserRole) if path_item else None
            key = next((r.get("key") for r in self.records if r.get("main_file_path") == path), None)
            if not key:
                return
            item.setData(Qt.ItemDataRole.UserRole, key)
        summary = (item.text() or "").strip()[:400]
        for rec in self.records:
            if rec.get("key") == key:
                rec["summary"] = summary
                rec["summary_manual"] = True
                break
        self.store.set_record_meta(key, summary=summary, summary_manual=True)
        item.setToolTip(summary or t("note_placeholder"))
        name = key.split("::", 1)[-1]
        self.status_label.setText(t("status_saved_note", name=name))

    def _warn(self, msg: str) -> None:
        QMessageBox.warning(self, t("app_error"), msg)

    def _log(self, msg: str) -> None:
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._logs.append(f"[{stamp}] {msg}")
        self._logs = self._logs[-800:]

    def refresh_metadata(self, auto: bool = False) -> None:
        if self._busy_fetch:
            return
        repo_ids = sorted({r["repo_id"] for r in self.records if r.get("repo_id")})
        if not repo_ids:
            return
        self._busy_fetch = True
        self.progress.setVisible(True)
        self.progress.setRange(0, len(repo_ids))
        self.progress.setValue(0)
        self.act_refresh.setEnabled(False)
        self.status_label.setText(t("status_fetching", done=0, total=len(repo_ids), name=""))
        self.fetch_manager.submit(repo_ids, i18n.language())

    def _on_fetch_progress(self, done: int, total: int, name: str) -> None:
        self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.status_label.setText(t("status_fetching", done=done, total=total, name=name))

    def _on_repo_fetched(self, meta: dict[str, Any]) -> None:
        repo_id = str(meta.get("repo_id") or "")
        if not repo_id:
            return
        matched = next((r.get("repo_id") for r in self.records if r.get("repo_id", "").lower() == repo_id.lower()), None)
        store_key = matched or repo_id
        self.repo_cache[store_key] = meta
        self.store.set_repo_cache(store_key, meta)
        changed_keys: set[str] = set()
        for rec in self.records:
            if rec.get("repo_id", "").lower() == repo_id.lower():
                self._apply_repo_to_record(rec, meta, save=True)
                changed_keys.add(rec["key"])
        self._refresh_rows_for_keys(changed_keys)
        self._update_total_label()

    def _refresh_rows_for_keys(self, keys: set[str]) -> None:
        if not keys:
            return
        rec_by_key = {r["key"]: r for r in self.records}
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        for row in range(self.table.rowCount()):
            item = self.table.item(row, self.COL_SUMMARY)
            if not item:
                continue
            key = item.data(Qt.ItemDataRole.UserRole)
            if key in keys:
                rec = rec_by_key.get(key)
                if rec:
                    self._set_row(row, rec)
        self.table.setSortingEnabled(True)
        self.table.blockSignals(False)

    def _on_repo_failed(self, repo_id: str, message: str) -> None:
        self._log(f"{repo_id}: {message}")
        if repo_id:
            cache = self.repo_cache.get(repo_id, {"repo_id": repo_id})
            cache["error"] = message
            self.repo_cache[repo_id] = cache

    def _on_fetch_done(self) -> None:
        self._busy_fetch = False
        self.progress.setVisible(False)
        self.act_refresh.setEnabled(True)
        ok = 0
        fail = 0
        for r in {x["repo_id"] for x in self.records}:
            meta = self.repo_cache.get(r)
            if meta and not meta.get("error") and (meta.get("likes") is not None or meta.get("downloads") is not None or meta.get("age_days") is not None):
                ok += 1
            elif meta and meta.get("error"):
                fail += 1
        self.status_label.setText(t("status_fetch_done", ok=ok, fail=fail))
        self._update_total_label()

    def _update_total_label(self) -> None:
        visible = self._visible_records()
        total = sum(int(r.get("total_bytes", 0) or 0) for r in visible)
        models = len({r.get("repo_id", "").lower() for r in visible})
        self.total_label.setText(t("status_total", records=len(visible), models=models, total=human_size(total)))

    def open_root_folder(self) -> None:
        root = self.model_root()
        if not root.exists():
            self._warn(t("root_not_exist", path=str(root)))
            return
        open_path(str(root))

    def change_root_dialog(self) -> None:
        dlg = RootDialog(self.model_root(), self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_root = dlg.selected_path()
        if not new_root:
            return
        if str(new_root.resolve()) == str(self.model_root().resolve()):
            return
        if not QMessageBox.question(self, t("dlg_change_root"), t("confirm_change_root", path=str(new_root)),
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            return
        self.store.set_setting("model_root", str(new_root))
        self.status_label.setText(t("status_root_changed", path=str(new_root)))
        self.rescan(start_fetch=True)

    def open_data_dir(self) -> None:
        p = self.store.path.parent
        p.mkdir(parents=True, exist_ok=True)
        open_path(str(p))

    def export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, t("menu_export_csv"), "mwfmanager.csv", "CSV (*.csv)")
        if not path:
            return
        rows = self._visible_records()
        headers = t_list("csv_headers")
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(headers)
                for r in rows:
                    w.writerow([
                        r.get("author", ""), r.get("model", ""), r.get("weight_file", ""),
                        r.get("main_file_path", ""),
                        r.get("architecture", ""), human_params(r.get("params_b")), r.get("quant", ""),
                        r.get("total_bytes", 0), human_size(int(r.get("total_bytes", 0) or 0)),
                        self._modality_display(str(r.get("modality") or "")), self._moe_display(str(r.get("moe") or "")),
                        r.get("likes", "") if r.get("likes") is not None else "",
                        r.get("downloads", "") if r.get("downloads") is not None else "",
                        r.get("age_days", "") if r.get("age_days") is not None else "",
                        r.get("summary", ""),
                        f"https://huggingface.co/{r.get('repo_id', '')}",
                    ])
            self.status_label.setText(t("status_opened", path=path))
        except Exception as exc:
            self._warn(t("err_save", detail=str(exc)))

    def show_logs(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle(t("log_title"))
        dlg.resize(760, 420)
        lay = QVBoxLayout(dlg)
        text = QTextBrowser()
        text.setPlainText("\n".join(self._logs) if self._logs else t("log_empty"))
        lay.addWidget(text)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        btns.rejected.connect(dlg.reject)
        btns.accepted.connect(dlg.accept)
        lay.addWidget(btns)
        dlg.exec()

    def show_about(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle(t("about_title"))
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(t("about_text"))
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        # make links clickable
        for lbl in box.findChildren(QLabel):
            lbl.setOpenExternalLinks(True)
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        box.exec()

    def closeEvent(self, event: Any) -> None:
        try:
            self.fetch_manager.shutdown()
        except Exception:
            pass
        try:
            if self._scan_thread is not None and self._scan_thread.isRunning():
                self._scan_thread.quit()
                self._scan_thread.wait(1000)
        except Exception:
            pass
        super().closeEvent(event)


class RootDialog(QDialog):
    def __init__(self, current: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("dlg_root_title"))
        self.resize(700, 170)
        self._path: Path | None = None
        self._mode = "open"
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(t("dlg_root_intro")))
        row = QHBoxLayout()
        self.edit = QLineEdit(str(current))
        row.addWidget(self.edit, 1)
        browse = QPushButton(t("btn_browse"))
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        lay.addLayout(row)
        self.hint = QLabel(t("root_same"))
        self.hint.setWordWrap(True)
        lay.addWidget(self.hint)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.change_btn = QPushButton(t("btn_change"))
        self.change_btn.setToolTip(t("tip_change_root"))
        btns.addButton(self.change_btn, QDialogButtonBox.ButtonRole.AcceptRole)
        btns.rejected.connect(self.reject)
        ok_btn = btns.button(QDialogButtonBox.StandardButton.Ok)
        if ok_btn:
            ok_btn.clicked.connect(self._accept_open)
        self.change_btn.clicked.connect(self._accept_change)
        lay.addWidget(btns)
        self.edit.textChanged.connect(self._update_hint)
        self._update_hint()

    def _update_hint(self) -> None:
        p = self._get_path()
        if p is None:
            self.hint.setText(t("root_invalid"))
            return
        self.hint.setText(t("root_changed"))

    def _browse(self) -> None:
        d = QFileDialog.getExistingDirectory(self, t("dlg_pick_root"), self.edit.text().strip())
        if d:
            self.edit.setText(d)

    def _get_path(self) -> Path | None:
        text = self.edit.text().strip()
        if not text:
            return None
        p = Path(text).expanduser()
        if not p.is_absolute():
            return None
        return p

    def _accept_open(self) -> None:
        p = self._get_path()
        if p is None:
            QMessageBox.warning(self, t("app_error"), t("root_invalid")); return
        if not p.exists():
            QMessageBox.warning(self, t("app_error"), t("root_not_exist", path=str(p))); return
        self._path = p
        self._mode = "open"
        open_path(str(p))
        self.accept()

    def _accept_change(self) -> None:
        p = self._get_path()
        if p is None:
            QMessageBox.warning(self, t("app_error"), t("root_invalid")); return
        if not p.exists():
            QMessageBox.warning(self, t("app_error"), t("root_not_exist", path=str(p))); return
        self._path = p
        self._mode = "change"
        self.accept()

    def selected_path(self) -> Path | None:
        return self._path if self._mode == "change" else None
