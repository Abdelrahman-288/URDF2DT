"""Save screenshots of the web UI screens (docs/design/screens/), using Edge or Chrome in headless mode.

Needs the dev servers running (python scripts/dev.py) and the Chromium-based browser installed.
    python scripts/capture_screens.py [--out docs/design/screens] [--browser <path to msedge or chrome>]
Each screen is captured after the UI has settled. The script drives the page with the DevTools protocol.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[1]
UI = "http://127.0.0.1:5173/"
PORT = 9333
PANDA = (ROOT / "robots/panda/panda_serial.urdf").as_posix()
SCARA = (ROOT / "robots/scara/scara_rrpr.urdf").as_posix()
DEFAULT_BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]


def find_browser(explicit: str | None) -> str:
    candidates = [explicit] if explicit else DEFAULT_BROWSERS + [shutil.which("msedge"), shutil.which("google-chrome")]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    raise SystemExit("No Edge or Chrome found. Pass --browser <path>.")


class Page:
    def __init__(self, ws):
        self.ws = ws
        self.next_id = 0

    async def call(self, method: str, **params):
        self.next_id += 1
        mid = self.next_id
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            message = json.loads(await self.ws.recv())
            if message.get("id") == mid:
                if "error" in message:
                    raise RuntimeError(f"{method}: {message['error']}")
                return message.get("result", {})

    async def js(self, expression: str):
        result = await self.call("Runtime.evaluate", expression=expression, awaitPromise=True, returnByValue=True)
        return result.get("result", {}).get("value")

    async def shot(self, path: Path):
        data = await self.call("Page.captureScreenshot", format="png")
        path.write_bytes(base64.b64decode(data["data"]))


async def settle(page: Page, seconds: float = 1.5) -> None:
    await asyncio.sleep(seconds)


async def run(args) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    profile = tempfile.mkdtemp(prefix="u2dt-shots-")
    browser = subprocess.Popen([
        find_browser(args.browser), "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
        "--enable-unsafe-swiftshader", "--hide-scrollbars", "--window-size=1440,900", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        targets = None
        for _ in range(60):
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list").read())
                break
            except OSError:
                time.sleep(0.5)
        page_target = next(t for t in targets if t["type"] == "page")
        async with websockets.connect(page_target["webSocketDebuggerUrl"], max_size=64 * 1024 * 1024) as ws:
            page = Page(ws)
            await page.call("Page.enable")
            await page.call("Runtime.enable")
            await page.call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)

            async def goto(hash_: str):
                await page.call("Page.navigate", url=UI + hash_)
                await settle(page, 2.0)

            await goto("#/start")
            await page.shot(out / "01-start.png")

            await page.js("document.querySelector('[data-action=open-sample]').click()")
            await settle(page, 3.5)
            await page.shot(out / "02-workspace.png")

            await page.js("location.hash = '#/kinematics'")
            await settle(page, 2.0)
            await page.shot(out / "03-kinematics.png")

            await page.js("location.hash = '#/dynamics'")
            await settle(page, 1.0)
            await page.shot(out / "04-dynamics.png")

            await page.js("location.hash = '#/analysis'")
            await settle(page, 1.0)
            await page.js("document.querySelector('form[data-form=ws] button').click()")
            await settle(page, 5.0)
            await page.shot(out / "05-analysis.png")
            await page.js("document.querySelector('input[name=view][value=\"2d\"]').click()")
            await settle(page, 1.0)
            await page.shot(out / "05b-analysis-2d.png")
            await page.js("document.querySelector('input[name=view][value=\"3d\"]').click()")
            await settle(page, 1.0)

            await page.js("location.hash = '#/structure'")
            await settle(page, 1.5)
            await page.shot(out / "06-structure.png")

            await page.js("location.hash = '#/settings'")
            await settle(page, 1.0)
            await page.shot(out / "07-settings.png")

            await page.js("location.hash = '#/reports'")
            await settle(page, 1.0)
            project = (Path(tempfile.gettempdir()) / "urdf2dt-screenshot-reports.sqlite").as_posix()
            await page.js("(() => { const i = document.querySelector('input[name=project]'); i.value = " + json.dumps(project)
                          + "; document.querySelector('form[data-form=report]').requestSubmit(); })()")
            await settle(page, 3.0)
            await page.shot(out / "13-reports.png")

            await page.js("location.hash = '#/start'")
            await settle(page, 1.0)
            upstream = (ROOT / "robots/ur5/ur5_upstream.urdf").as_posix()
            await page.js("(() => { document.querySelector('#path-input').value = " + json.dumps(upstream)
                          + "; document.querySelector('form[data-form=open-path]').requestSubmit(); })()")
            await settle(page, 2.5)
            await page.shot(out / "14-open-tip-choice.png")

            await page.js("location.hash = '#/workspace'")
            await settle(page, 2.0)
            await page.js("document.dispatchEvent(new KeyboardEvent('keydown', {key: 'k', ctrlKey: true, bubbles: true}))")
            await settle(page, 0.8)
            await page.shot(out / "08-command-palette.png")
            await page.js("document.querySelector('.palette')?.remove()")

            await page.js("localStorage.setItem('urdf2dt.settings', JSON.stringify({precision: 4, angleUnit: 'deg', theme: 'light'})); location.hash = '#/start'; location.reload()")
            await settle(page, 2.5)
            await page.js("document.querySelector('[data-action=open-sample]').click()")
            await settle(page, 3.5)
            await page.shot(out / "09-workspace-light-degrees.png")

            await page.call("Emulation.setDeviceMetricsOverride", width=1024, height=768, deviceScaleFactor=1, mobile=False)
            await settle(page, 1.5)
            await page.shot(out / "10-workspace-1024.png")
            await page.js("localStorage.setItem('urdf2dt.settings', JSON.stringify({precision: 4, angleUnit: 'rad', theme: 'night'})); location.reload()")
            await settle(page, 2.5)
            await page.js("document.querySelector('[data-action=open-sample]') ? 1 : 0")
            await page.call("Emulation.setDeviceMetricsOverride", width=1440, height=900, deviceScaleFactor=1, mobile=False)

            await page.js("location.hash = '#/start'")
            await settle(page, 1.5)
            await page.js(f"document.querySelector('#path-input').value = {json.dumps(PANDA)}; document.querySelector('form[data-form=open-path] button').click()")
            await settle(page, 5.0)
            await page.shot(out / "11-workspace-panda-meshes.png")

            await page.js("location.hash = '#/start'")
            await settle(page, 1.5)
            await page.js(f"document.querySelector('#path-input').value = {json.dumps(SCARA)}; document.querySelector('form[data-form=open-path] button').click()")
            await settle(page, 4.0)
            await page.shot(out / "12-workspace-scara.png")
    finally:
        browser.terminate()
        shutil.rmtree(profile, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture the web UI screens")
    parser.add_argument("--out", default=str(ROOT / "docs/design/screens"))
    parser.add_argument("--browser", default=None)
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
