"""Drives the real desktop window with real mouse events and Qt's own Open and Save dialogs.

Run by tests/test_window.py in its own process: python window_driver.py <robot.urdf> <work folder>.
Prints one JSON line with what a person would have seen.
"""

from __future__ import annotations

import json
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api"), str(ROOT / "urdf2dt-desktop" / "portable")]

from PySide6.QtCore import QEvent, QEventLoop, QPoint, QPointF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit  # noqa: E402

import app_window  # noqa: E402
from app_bridge import register_scheme  # noqa: E402
from urdf2dt_api.app import create_app  # noqa: E402


def pause(ms: int) -> None:
    """Let the window run. (QTest.qWait keeps Python's lock, which starves the engine's threads.)"""
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


class Driver:
    def __init__(self, work: Path):
        register_scheme()
        QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)  # so the test can type in them
        self.app = QApplication(sys.argv[:1])
        self.window = app_window.Window(create_app(ROOT / "urdf2dt-web" / "dist"), storage=f"urdf2dt-test-{work.name}")
        # A real window, but outside the screen: Qt's "offscreen" platform cannot draw WebGL reliably.
        self.window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        if sys.platform != "linux":  # there the test has a virtual screen, and an unseen window stops drawing
            self.window.move(-6000, 100)
        self.window.show()
        self.window.start()

    def js(self, code: str):
        loop, out = QEventLoop(), []
        self.window.page.runJavaScript(f"JSON.stringify((() => {{ return {code}; }})() ?? null)", 0,
                                       lambda value: (out.append(value), loop.quit()))
        QTimer.singleShot(10000, loop.quit)
        loop.exec()
        return json.loads(out[0]) if out and out[0] else None

    def wait(self, what: str, code: str, seconds: float = 20):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            value = self.js(code)
            if value:
                return value
            pause(80)
        raise SystemExit(f"timed out waiting for {what}; the screen says: {self.js('document.body.innerText.slice(0, 1500)')}")

    def point(self, selector: str, fraction: float = 0.5) -> QPoint:
        x, y = self.wait(selector, f"""(() => {{ const e = document.querySelector({selector!r}); if (!e) return null;
            e.scrollIntoView({{block: 'center'}}); const r = e.getBoundingClientRect();
            return [r.x + r.width * {fraction}, r.y + r.height / 2]; }})()""")
        return QPoint(round(x), round(y))

    @property
    def surface(self):
        return self.window.view.focusProxy()

    def click(self, selector: str) -> None:
        QTest.mouseClick(self.surface, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, self.point(selector))

    def drag(self, start: QPoint, end: QPoint, steps: int = 12) -> None:
        left = Qt.MouseButton.LeftButton
        QTest.mouseMove(self.surface, start)
        pause(60)
        QTest.mousePress(self.surface, left, Qt.KeyboardModifier.NoModifier, start)
        for i in range(1, steps + 1):
            at = QPointF(start + (end - start) * (i / steps))
            # QTest.mouseMove reports no pressed button, which the page reads as "not dragging".
            QApplication.sendEvent(self.surface, QMouseEvent(QEvent.Type.MouseMove, at, self.surface.mapToGlobal(at),
                                                             Qt.MouseButton.NoButton, left, Qt.KeyboardModifier.NoModifier))
            pause(25)
        QTest.mouseRelease(self.surface, left, Qt.KeyboardModifier.NoModifier, end)

    def answer_dialog(self, path: str) -> None:
        """Types ``path`` into the next file dialog and accepts it."""
        def attempt() -> None:
            dialog = QApplication.activeModalWidget()
            if not isinstance(dialog, QFileDialog):
                QTimer.singleShot(100, attempt)
                return
            dialog.findChild(QLineEdit).setText(path)
            dialog.accept()
        QTimer.singleShot(100, attempt)

    def go(self, route: str) -> None:
        self.js(f"(location.hash = '#/{route}', true)")


# Every cell of the DH table lies inside its panel, and nothing in it is cut off.
DH_WHOLE = """(() => { const box = document.querySelector('[data-role="dh"]'), right = box.getBoundingClientRect().right + 1;
    const cells = [...box.querySelectorAll('th, td')];
    return cells.length > 4 && box.scrollWidth <= box.clientWidth
        && cells.every((c) => c.getBoundingClientRect().right <= right && c.scrollWidth <= c.clientWidth + 1); })()"""


def main() -> None:
    robot, work = sys.argv[1], Path(sys.argv[2])
    seen: dict[str, object] = {}
    d = Driver(work)
    joint = "Number(document.querySelector('input[data-joint=\"0\"]').value)"

    d.wait("the start screen", "!!document.querySelector('[data-action=\"browse\"]')")
    d.js("(localStorage.clear(), true)")  # the test profile outlives the test
    d.answer_dialog(robot)
    d.click('[data-action="browse"]')
    d.wait("the robot", "/meshes/.test(document.querySelector('[data-role=\"viewport-status\"]')?.textContent ?? '')")
    d.wait("the DH table", "document.querySelectorAll('[data-role=\"dh\"] tbody tr').length > 0")
    seen["tip"] = d.js("document.querySelector('[data-role=\"tip\"]')?.value")

    seen["dh_whole"] = [d.js(DH_WHOLE)]
    d.go("settings")
    d.wait("the settings", "!!document.querySelector('[name=\"precision\"]')")
    for digits in (12, 4):
        d.js(f"(document.querySelector('[name=\"precision\"]').value = '{digits}', true)")
        d.click('[data-form="settings"] button[type="submit"]')
        d.wait("the setting", f"document.body.innerText.includes('{digits} decimals')")
        if digits == 12:
            d.go("workspace")
            d.wait("the long DH table", "/\\.\\d{12}/.test(document.querySelector('[data-role=\"dh\"]')?.textContent ?? '')")
            seen["dh_whole"].append(d.js(DH_WHOLE))
            d.go("settings")
            d.wait("the settings", "!!document.querySelector('[name=\"precision\"]')")
    d.go("workspace")
    d.wait("the robot again", "/meshes/.test(document.querySelector('[data-role=\"viewport-status\"]')?.textContent ?? '')")

    d.js("(document.querySelector('[data-add-obstacle=\"Ball\"]').click(), true)")
    size = '[data-obstacle="0"][data-field="size0"]'  # a ball bigger than the robot must touch it
    d.js(f"(() => {{ const e = document.querySelector('{size}'); e.value = '3'; e.dispatchEvent(new Event('change', {{bubbles: true}})); return true; }})()")
    d.wait("the obstacle to be touched", "/touches Ball/.test(document.querySelector('[data-role=\"checks\"]').textContent)")
    seen["obstacle"] = True
    d.click('[data-remove-obstacle="0"]')
    d.wait("the obstacle to go", "!/Ball/.test(document.querySelector('[data-role=\"checks\"]').textContent)")

    before = d.js(joint)
    d.drag(d.point('input[data-joint="0"]', 0.5), d.point('input[data-joint="0"]', 0.8))
    d.wait("the slider to move", f"{joint} !== {before}")
    seen["dragged"] = [before, d.js(joint)]
    d.click('[data-action="undo"]')
    d.wait("undo", f"{joint} === {before}")
    seen["undone"] = d.js(joint)

    d.click('[data-action="save-pose"]')
    d.wait("the first saved pose", "document.body.innerText.includes('Saved as Pose 1')")  # clicks arrive later than scripts
    d.js("(document.querySelector('[data-action=\"random\"]').click(), document.querySelector('[data-action=\"save-pose\"]').click(), true)")
    seen["checks"] = d.wait("the checks", "document.querySelector('[data-role=\"checks\"]')?.textContent")

    d.go("motion")
    d.wait("two saved poses", "document.querySelectorAll('.pose-list li').length === 2")
    d.click('[data-form="motion"] button[type="submit"]')
    d.wait("the motion", "document.querySelectorAll('.chart').length >= 3")
    d.click('[data-action="play"]')
    d.wait("playback", "document.querySelector('[data-role=\"clock\"]').textContent > '0.10 s'")
    seen["motion"] = d.js("document.querySelector('[data-role=\"summary\"]').textContent")

    d.js(f"(localStorage.setItem('urdf2dt.library', {json.dumps(str(work / 'library.sqlite'))}), true)")
    d.go("projects")
    d.wait("a missing library", "document.querySelector('[data-role=\"error\"] p')?.textContent")
    d.click('[data-form="save"] button[type="submit"]')
    d.wait("the saved project", "document.querySelectorAll('.project').length === 1")
    d.js("(document.querySelector('[data-form=\"note\"] [name=\"body\"]').value = 'Check joint 4', true)")
    d.js("(document.querySelector('.project details').open = true)")
    d.click('[data-form="note"] button[type="submit"]')
    seen["note"] = d.wait("the note", "document.querySelector('.notes p')?.textContent")

    d.go("kinematics")
    d.wait("the prefilled target", "document.querySelector('[data-form=\"ik\"] [name=\"z\"]')?.value")
    d.click('[data-form="ik"] button[type="submit"]')
    seen["ik"] = d.wait("an IK answer", "document.querySelector('[data-role=\"ik\"] p')?.textContent")

    d.go("reports")
    d.wait("the report form", "!!document.querySelector('[data-form=\"report\"]')")
    d.js(f"(document.querySelector('[data-form=\"report\"] [name=\"project\"]').value = {json.dumps(str(work / 'p.sqlite'))}, true)")
    d.click('[data-form="report"] button[type="submit"]')
    d.wait("the finished report", "!!document.querySelector('[data-role=\"report\"] a[download], a[download]')")
    saved = work / "saved-report.html"
    d.answer_dialog(str(saved))
    d.click("a[download]")
    end = time.monotonic() + 15
    while not saved.is_file() and time.monotonic() < end:
        pause(100)
    seen["saved_bytes"] = saved.stat().st_size if saved.is_file() else 0

    seen["recent"] = d.js("(localStorage.length)")
    seen["remembers"] = not d.window.profile.isOffTheRecord()
    with socket.socket() as probe:
        probe.settimeout(1)
        seen["port_open"] = probe.connect_ex(("127.0.0.1", 8765)) == 0
    d.window.close()
    print("SEEN " + json.dumps(seen), flush=True)


if __name__ == "__main__":
    main()
