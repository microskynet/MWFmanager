"""MWFmanager entry point."""
from __future__ import annotations

import getpass
import re
import sys
import traceback
from pathlib import Path

from PyQt6.QtCore import QLockFile
from PyQt6.QtWidgets import QApplication, QMessageBox

import i18n
from i18n import t
from hf_api import FetchManager
from storage import Store
from ui import MainWindow


def _excepthook(exc_type, exc, tb) -> None:
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    sys.stderr.write(text)
    try:
        box = QMessageBox()
        box.setIcon(QMessageBox.Icon.Critical)
        box.setWindowTitle(t("app_error"))
        box.setText(f"{exc_type.__name__}: {exc}")
        box.setDetailedText(text)
        box.exec()
    except Exception:
        pass


def _acquire_lock(app: QApplication) -> QLockFile | None:
    user = re.sub(r"[^A-Za-z0-9_]", "_", getpass.getuser())
    lock_path = Path(QApplication.instance().property("lock_dir") or Path.home())  # not used
    lock = QLockFile(str(Path.home() / f".mwfmanager_{user}.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        return None
    app._instance_lock = lock  # type: ignore[attr-defined]
    return lock


def main() -> None:
    sys.excepthook = _excepthook
    app = QApplication(sys.argv)
    app.setApplicationName("MWFmanager")
    app.setOrganizationName("MWFmanager")

    lock = _acquire_lock(app)
    # if lock fails, still run (best-effort single instance)

    store = Store()
    lang = store.settings("language", "") or i18n.system_language()
    i18n.set_language(lang, notify=False)

    fetch_manager = FetchManager(app)
    window = MainWindow(store, fetch_manager)
    window.show()
    code = app.exec()

    try:
        fetch_manager.shutdown()
    except Exception:
        pass
    try:
        if lock is not None and lock.isLocked():
            lock.unlock()
    except Exception:
        pass
    sys.exit(code)


if __name__ == "__main__":
    main()
