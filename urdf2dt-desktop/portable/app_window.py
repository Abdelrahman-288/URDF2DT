"""The desktop window: the local web UI in a Qt web view, like a normal program (no browser, no console).

Closing the window ends the app. Downloads (reports) are saved through a normal Save dialog, and the
Start screen's Browse button asks for a URDF through the normal Open dialog: the page calls
``prompt(PICK_URDF)``, which this window answers with the chosen path (an empty answer is a cancel).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

PICK_URDF = "urdf2dt:pick-urdf"  # the same text is in urdf2dt-web/src/views/start.ts


def make_page_class(pick: Callable[[], str]):
    """A web page whose prompt(PICK_URDF) returns ``pick()``; other prompts behave as usual."""
    from PySide6.QtWebEngineCore import QWebEnginePage

    class Page(QWebEnginePage):
        def javaScriptPrompt(self, origin, message, default):  # noqa: N802  (Qt's name)
            if message == PICK_URDF:
                return True, pick()
            return super().javaScriptPrompt(origin, message, default)

    return Page


def run_window(url: str, icon: Path | None, on_shown: Callable[[], None]) -> int:
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QIcon
    from PySide6.QtWebEngineCore import QWebEngineDownloadRequest, QWebEngineProfile
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow

    app = QApplication.instance() or QApplication([])
    app.setApplicationName("URDF2DT")
    window = QMainWindow()
    window.setWindowTitle("URDF2DT")
    if icon is not None and icon.is_file():
        window.setWindowIcon(QIcon(str(icon)))
        app.setWindowIcon(QIcon(str(icon)))
    window.setMinimumSize(1024, 700)
    window.resize(1440, 900)
    window.setStyleSheet("QMainWindow { background: #0d1117; }")  # no white flash before the page paints

    QWebEngineProfile.defaultProfile().clearHttpCache()  # after an update, never show the old screens
    view = QWebEngineView(window)

    def pick_urdf() -> str:
        path, _ = QFileDialog.getOpenFileName(window, "Open a robot", "", "Robot description (*.urdf *.xml);;All files (*)")
        return path.replace("/", "\\") if path and sys.platform == "win32" else path

    view.setPage(make_page_class(pick_urdf)(view))
    view.page().setBackgroundColor("#0d1117")
    window.setCentralWidget(view)

    def save(download: QWebEngineDownloadRequest) -> None:
        suggested = str(Path(download.downloadDirectory()) / download.downloadFileName())
        target, _ = QFileDialog.getSaveFileName(window, "Save", suggested)
        if not target:
            download.cancel()
            return
        download.setDownloadDirectory(str(Path(target).parent))
        download.setDownloadFileName(Path(target).name)
        download.accept()

    view.page().profile().downloadRequested.connect(save)

    shown = False

    def loaded(_ok: bool) -> None:
        nonlocal shown
        if not shown:  # show the window once the first page is painted, then drop the loading screen
            shown = True
            window.showMaximized()
            on_shown()

    view.loadFinished.connect(loaded)
    view.load(QUrl(url))
    return app.exec()
