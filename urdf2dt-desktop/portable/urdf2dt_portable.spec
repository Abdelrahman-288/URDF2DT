# PyInstaller spec for the portable app (folder build), plan phase 6. Run by build_portable.py from the repository root.
# The launcher starts the API, serves the built web UI and opens the browser. Matplotlib stays in: PDF reports use it.
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parents[1]  # noqa: F821  (SPECPATH is the spec's folder, portable/)

a = Analysis(  # noqa: F821
    [str(ROOT / "urdf2dt-desktop" / "portable" / "launcher.py")],
    pathex=[str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api")],
    binaries=[],
    datas=[
        (str(ROOT / "urdf2dt-web" / "dist"), "web"),
        (str(ROOT / "robots" / "ur5" / "ur5_serial.urdf"), "robots/ur5"),
    ],
    hiddenimports=[
        "uvicorn.logging",
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan.on",
    ],
    excludes=["tkinter", "PySide6", "PyQt5", "PyQt6", "IPython", "jupyter", "pyvista"],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="URDF2DT",
    debug=False,
    strip=False,
    upx=False,
    console=True,  # the console shows the address and is closed to stop the app
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="URDF2DT",
)
