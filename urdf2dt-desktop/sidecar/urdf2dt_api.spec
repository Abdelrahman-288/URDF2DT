# PyInstaller spec for the API sidecar (phase 5, step 5). Build from the repository root:
#   .venv312\Scripts\pyinstaller urdf2dt-desktop\sidecar\urdf2dt_api.spec --noconfirm --distpath urdf2dt-desktop\src-tauri\binaries
# Then rename the output to the Tauri sidecar name for the host triple (see BUILD.md).
# The web UI and the UR5 sample are not bundled here: Tauri ships them as resources (tauri.conf.json).
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parents[1]  # noqa: F821  (SPECPATH is set by PyInstaller)

a = Analysis(  # noqa: F821
    [str(ROOT / "urdf2dt-api" / "urdf2dt_api" / "__main__.py")],
    pathex=[str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api")],
    binaries=[],
    datas=[],
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
    ],
    excludes=["tkinter", "matplotlib", "PyQt5", "PySide6", "IPython", "jupyter"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="urdf2dt-api",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)
