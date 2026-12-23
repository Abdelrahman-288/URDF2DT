"""The desktop window. The screens and the robot engine both run inside this process (see app_bridge.py).

Closing the window ends the app. Reports are saved through a normal Save dialog, and Browse asks for a
file through the normal Open dialog: the page calls ``prompt(PICK_URDF)``, which this window answers with
the chosen path (an empty answer is a cancel).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from PySide6.QtCore import QEvent, QObject, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWebEngineCore import (
    QWebEngineDownloadRequest, QWebEnginePage, QWebEngineProfile, QWebEngineScript, QWebEngineSettings)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow

# Draw the 3D view in software when there is no usable graphics card (virtual machines, remote desktops, old
# laptops). Chromium calls it unsafe because of hostile web pages; this window only shows its own screens.
os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (
    os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "") + " --ignore-gpu-blocklist --enable-unsafe-swiftshader").strip()

from app_bridge import HOME, SCHEME, AppScheme, register_scheme  # noqa: E402

# The same texts are in urdf2dt-web/src/lib/native.ts.
PICK_URDF = "urdf2dt:pick-urdf"
PICK_PROJECT = "urdf2dt:pick-project"
OPEN_MANUAL = "urdf2dt:open-manual"
MANUAL = Path(os.environ.get("URDF2DT_ROOT") or Path(__file__).resolve().parents[2]) / "User Manual" / "URDF2DT_User_Manual.pdf"
FILTERS = {PICK_URDF: "Robot description (*.urdf *.xacro *.xml);;All files (*)",
           PICK_PROJECT: "URDF2DT project (project.json *.zip *.urdf2dt *.sqlite);;All files (*)"}


class Page(QWebEnginePage):
    """Shows only the app's own screens; web links open in the normal browser."""

    def __init__(self, profile: QWebEngineProfile, pick: Callable[[str], str], parent: QObject | None = None):
        super().__init__(profile, parent)
        self._pick = pick

    def javaScriptPrompt(self, origin, message, default):  # noqa: N802  (Qt's name)
        if message in FILTERS:
            return True, self._pick(message)
        if message == OPEN_MANUAL:
            opened = MANUAL.is_file() and QDesktopServices.openUrl(QUrl.fromLocalFile(str(MANUAL)))
            return True, "ok" if opened else ""
        return super().javaScriptPrompt(origin, message, default)

    def acceptNavigationRequest(self, url, kind, is_main_frame):  # noqa: N802  (Qt's name)
        if url.scheme() in (SCHEME.decode(), "about", "data", "blob") or not is_main_frame:
            return True
        if url.scheme() == "https" and kind == QWebEnginePage.NavigationType.NavigationTypeLinkClicked:
            QDesktopServices.openUrl(url)
        return False


def native(path: str) -> str:
    return path.replace("/", "\\") if path and sys.platform == "win32" else path


class Window(QMainWindow):
    def __init__(self, engine: Any, icon: Path | None = None, storage: str = "urdf2dt"):
        super().__init__()
        self.setWindowTitle("URDF2DT")
        if icon is not None and icon.is_file():
            self.setWindowIcon(QIcon(str(icon)))
        self.setMinimumSize(1024, 700)
        self.resize(1440, 900)
        self.setStyleSheet("QMainWindow { background: #0d1117; }")  # no white flash before the page paints
        # A named profile keeps recent robots, settings and crash recovery between runs (the default one forgets).
        self.profile = QWebEngineProfile(storage, self)
        self.profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.NoCache)
        self.scheme = AppScheme(engine, self)
        self.profile.installUrlSchemeHandler(SCHEME, self.scheme)
        self.profile.downloadRequested.connect(self.save)
        self.view = QWebEngineView(self)
        self.page = Page(self.profile, self.pick, self.view)
        self.page.setBackgroundColor("#0d1117")
        self.page.settings().setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        self.view.setPage(self.page)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)  # no Back / Reload / View source
        self.setCentralWidget(self.view)

    def pick(self, what: str) -> str:
        path, _ = QFileDialog.getOpenFileName(self, "Open", "", FILTERS[what])
        return native(path)

    def save(self, download: QWebEngineDownloadRequest) -> None:
        folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
        target, _ = QFileDialog.getSaveFileName(self, "Save", str(Path(folder) / download.downloadFileName()))
        if not target:
            download.cancel()
            return
        download.setDownloadDirectory(str(Path(target).parent))
        download.setDownloadFileName(Path(target).name)
        download.accept()

    def open_robot(self, path: str) -> None:
        """Open a robot file in the running window (double-clicked file, or dropped on the app)."""
        self.page.runJavaScript(f"location.hash = '#/start?open=' + encodeURIComponent({json.dumps(native(path))})")

    def start(self, robot: str | None = None) -> None:
        self.view.load(QUrl(HOME + (f"#/start?open={quote(native(robot), safe='')}" if robot else "")))

    def closeEvent(self, event) -> None:  # noqa: N802  (Qt's name)
        self.view.setPage(None)  # the page must go before its profile, or Qt warns and may crash on exit
        self.page.deleteLater()
        super().closeEvent(event)


class App(QApplication):
    """macOS sends a double-clicked file as an event to the application instead of a command-line argument.

    Not an application-wide event filter: that would also wrap objects Qt is still building, which crashes.
    """

    window: Window | None = None

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.FileOpen and event.file() and self.window is not None:
            self.window.open_robot(event.file())
            return True
        return super().event(event)


# Opens the sample arm through the screens, and reports what a person would see.
SELF_TEST = """
(async () => {
  const wait = async (what, test) => {
    for (let i = 0; i < 300; i++) { if (test()) return; await new Promise((r) => setTimeout(r, 100)); }
    throw new Error("timed out waiting for " + what);
  };
  try {
    await wait("the start screen", () => document.querySelector('[data-action="open-sample"]'));
    document.querySelector('[data-action="open-sample"]').click();
    await wait("the 3D view", () => /meshes/.test(document.querySelector('[data-role="viewport-status"]')?.textContent ?? ""));
    await wait("the DH table", () => document.querySelectorAll('[data-role="dh"] tbody').length === 6);
    const post = async (path, body) => {
      const reply = await fetch("/api" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (Number(reply.headers.get("X-Status") ?? reply.status) >= 300) throw new Error(path + ": " + (await reply.text()).slice(0, 300));
      return reply;
    };
    const zero = [0, 0, 0, 0, 0, 0], bent = [0.5, -1, 1, 0, 0.5, 0];
    const checks = await (await post("/robots/r1/check", { q: bent, floor_m: 0 })).json();
    if (!checks.geometry_links && !Array.isArray(checks.contacts)) throw new Error("no collision check");
    await post("/robots/r1/motion", { poses: [zero, bent] });
    await post("/robots/r1/simulate", { q: bent, seconds: 0.2 });
    await post("/robots/r1/reports", { format: "pdf", project: PROJECT });
    const crowded = await (await post("/robots/r1/motion", { poses: [zero, bent], path: "smooth", obstacles: [
      { name: "Ball", kind: "sphere", size_m: [3], xyz_m: [0, 0, 0] }] })).json();
    if (!crowded.collisions.length) throw new Error("the obstacle was not noticed");
    // Only reported: the computer may be offline.
    const update = await fetch("/api/update/check", { method: "POST" });
    window.selfTest = "ok, update check " + (update.headers.get("X-Status") ?? update.status);
  } catch (error) { window.selfTest = String(error); }
})();
"""


def run_window(engine: Any, icon: Path | None, on_shown: Callable[[], None], robot: str | None = None,
               self_test: Path | None = None) -> int:
    register_scheme()
    app = App(sys.argv[:1])
    app.setApplicationName("URDF2DT")
    if icon is not None and icon.is_file():
        app.setWindowIcon(QIcon(str(icon)))
    window = Window(engine, icon, storage="urdf2dt" if self_test is None else "urdf2dt-self-test")
    app.window = window
    shown = False

    def loaded(ok: bool) -> None:
        nonlocal shown
        if shown:
            return
        shown = True  # show the window once the first page is painted, then drop the loading screen
        window.showMaximized()
        on_shown()
        if self_test is not None:
            _self_test(app, window, ok, self_test)

    window.view.loadFinished.connect(loaded)
    window.start(robot)
    return app.exec()


def _self_test(app: QApplication, window: Window, loaded: bool, out: Path) -> None:
    window.page.runJavaScript(SELF_TEST.replace("PROJECT", json.dumps(str(out.with_suffix(".sqlite")))))
    timer = QTimer(window)

    def check(value: object) -> None:
        if value:
            timer.stop()
            out.write_text(json.dumps({"loaded": loaded, "result": value, "manual": MANUAL.is_file()}), encoding="utf-8")
            app.exit(0 if loaded and str(value).startswith("ok") and MANUAL.is_file() else 1)

    world = QWebEngineScript.ScriptWorldId.MainWorld.value
    timer.timeout.connect(lambda: window.page.runJavaScript("window.selfTest ?? ''", world, check))
    timer.start(300)
