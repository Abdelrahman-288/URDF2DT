# PyInstaller spec for the portable app (folder build), plan phase 6. Run by build_portable.py from the repository root.
# The launcher starts the API, serves the built web UI and opens the browser. Matplotlib stays in: PDF reports use it.
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parents[1]  # noqa: F821  (SPECPATH is the spec's folder, portable/)
sys.path.insert(0, str(Path(SPECPATH)))  # noqa: F821
from splash_image import draw_icon, draw_splash  # noqa: E402

# The bootloader shows this the moment the exe starts; launcher.py updates its text and closes it.
# PyInstaller has no splash on macOS, so it is left out there.
SPLASH = sys.platform != "darwin"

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
splash_parts = []
if SPLASH:
    image = draw_splash(Path(workpath) / "splash.png")  # noqa: F821
    splash = Splash(  # noqa: F821
        str(image),
        binaries=a.binaries,
        datas=a.datas,
        text_pos=(40, 266),
        text_size=10,
        text_color="#8b949e",
        text_font="{Segoe UI}" if sys.platform == "win32" else "TkDefaultFont",  # braces: PyInstaller passes it to Tcl unquoted
        minify_script=True,
    )
    splash_parts = [splash, splash.binaries]
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    *splash_parts[:1],
    [],
    exclude_binaries=True,
    name="URDF2DT",
    icon=str(draw_icon(Path(workpath) / "urdf2dt.ico")) if sys.platform == "win32" else None,  # noqa: F821
    debug=False,
    strip=False,
    upx=False,
    console=True,  # the console shows the address and is closed to stop the app
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    *splash_parts[1:],
    strip=False,
    upx=False,
    name="URDF2DT",
)
