"""Answers the window's requests inside this process: no server, no port, nothing a web browser could open.

The window loads ``urdf2dt://app/``. Qt hands every request for that scheme to ``AppScheme``, which runs
it through the same FastAPI app the tests use (an ASGI call) and gives the reply back to the window.
Qt cannot set an HTTP status on such a reply, so the status travels in the ``X-Status`` header and
urdf2dt-web/src/lib/transport.ts puts it back.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any
from urllib.parse import unquote

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QObject, Qt, Signal, Slot
from PySide6.QtWebEngineCore import QWebEngineUrlRequestJob, QWebEngineUrlScheme, QWebEngineUrlSchemeHandler

SCHEME = b"urdf2dt"
HOME = "urdf2dt://app/"


def register_scheme() -> None:
    """Must run before the QApplication exists."""
    if QWebEngineUrlScheme.schemeByName(QByteArray(SCHEME)).name() == SCHEME:
        return
    scheme = QWebEngineUrlScheme(QByteArray(SCHEME))
    scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    flag = QWebEngineUrlScheme.Flag
    scheme.setFlags(flag.SecureScheme | flag.CorsEnabled | flag.FetchApiAllowed)
    QWebEngineUrlScheme.registerScheme(scheme)


async def call_app(app: Any, method: str, path: str, query: str, headers: dict[bytes, bytes],
                   body: bytes) -> tuple[int, dict[bytes, bytes], bytes]:
    """One request through an ASGI app: (status, headers, body)."""
    status, reply_headers, chunks = 500, {}, []
    pending = [{"type": "http.request", "body": body, "more_body": False}]

    async def receive() -> dict[str, Any]:
        if pending:
            return pending.pop()
        await asyncio.Event().wait()  # the window never disconnects early
        raise AssertionError("unreachable")

    async def send(message: dict[str, Any]) -> None:
        nonlocal status, reply_headers
        if message["type"] == "http.response.start":
            status = message["status"]
            reply_headers = {k.lower(): v for k, v in message["headers"]}
        elif message["type"] == "http.response.body":
            chunks.append(message.get("body", b""))

    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http",
               "path": unquote(path), "raw_path": path.encode(), "query_string": query.encode(), "root_path": "",
               "headers": [(k.lower(), v) for k, v in headers.items()], "client": None, "server": ("app", None)},
              receive, send)
    return status, reply_headers, b"".join(chunks)


class AppScheme(QWebEngineUrlSchemeHandler):
    """Runs requests on a background event loop, so a long computation never freezes the window."""

    _done = Signal(int, int, object, bytes)

    def __init__(self, app: Any, parent: QObject | None = None):
        super().__init__(parent)
        self._app = app
        self._jobs: dict[int, QWebEngineUrlRequestJob] = {}
        self._next = 0
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, daemon=True).start()
        self._done.connect(self._reply, Qt.ConnectionType.QueuedConnection)

    def requestStarted(self, job: QWebEngineUrlRequestJob) -> None:  # noqa: N802  (Qt's name)
        self._next += 1
        key = self._next
        self._jobs[key] = job
        job.destroyed.connect(lambda *_: self._jobs.pop(key, None))
        device = job.requestBody()
        body = b""
        if device is not None:
            if not device.isOpen():
                device.open(QIODevice.OpenModeFlag.ReadOnly)
            body = bytes(device.readAll().data())
        url = job.requestUrl()
        headers = {bytes(k.data()): bytes(v.data()) for k, v in job.requestHeaders().items()}
        asyncio.run_coroutine_threadsafe(
            self._run(key, bytes(job.requestMethod().data()).decode(), url.path(), url.query(), headers, body), self._loop)

    async def _run(self, key: int, method: str, path: str, query: str, headers: dict[bytes, bytes], body: bytes) -> None:
        try:
            status, reply_headers, data = await call_app(self._app, method, path, query, headers, body)
        except Exception as exc:  # noqa: BLE001  (the window must always get an answer)
            import traceback

            traceback.print_exc()  # goes to urdf2dt.log in the packaged app
            text = f"The robot engine failed: {type(exc).__name__}: {exc}".replace("\\", "/").replace('"', "'")
            status, reply_headers = 500, {b"content-type": b"application/json"}
            data = ('{"error":{"code":"internal","message":"%s"}}' % text.replace("\n", " ")).encode()
        self._done.emit(key, status, reply_headers, data)

    @Slot(int, int, object, bytes)
    def _reply(self, key: int, status: int, headers: dict[bytes, bytes], data: bytes) -> None:
        job = self._jobs.pop(key, None)
        if job is None:
            return  # the page moved on
        extra = {QByteArray(name): [QByteArray(value)] for name, value in headers.items() if name.startswith(b"x-")}
        extra[QByteArray(b"X-Status")] = [QByteArray(str(status).encode())]
        extra[QByteArray(b"Cache-Control")] = [QByteArray(b"no-store")]
        job.setAdditionalResponseHeaders(extra)
        buffer = QBuffer(job)
        buffer.setData(QByteArray(data))
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        job.reply(QByteArray(headers.get(b"content-type", b"application/octet-stream").split(b";")[0]), buffer)
