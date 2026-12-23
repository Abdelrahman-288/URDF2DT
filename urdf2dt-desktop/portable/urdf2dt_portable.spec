# PyInstaller spec for the portable app (folder build), plan phase 6. Run by build_portable.py from the repository root.
# The launcher runs the engine and shows the screens in a Qt window (app_window.py). Matplotlib stays in: PDF reports use it.
import re
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

ROOT = Path(SPECPATH).resolve().parents[1]  # noqa: F821  (SPECPATH is the spec's folder, portable/)
sys.path.insert(0, str(Path(SPECPATH)))  # noqa: F821
from splash_image import draw_icon, draw_splash  # noqa: E402

sys.path.insert(0, str(ROOT / "urdf2dt-core"))
from urdf2dt.version import APP_VERSION  # noqa: E402

# The bootloader shows this the moment the exe starts; launcher.py updates its text and closes it.
# PyInstaller has no splash on macOS, so it is left out there.
SPLASH = sys.platform != "darwin"
ICON = draw_icon(Path(workpath) / "urdf2dt.ico")  # noqa: F821  (exe icon, and the window icon at run time)

a = Analysis(  # noqa: F821
    [str(ROOT / "urdf2dt-desktop" / "portable" / "launcher.py")],
    pathex=[str(ROOT / "urdf2dt-core"), str(ROOT / "urdf2dt-api"), str(Path(SPECPATH))],  # noqa: F821
    binaries=collect_dynamic_libs("mujoco"),
    datas=[
        (str(ROOT / "urdf2dt-web" / "dist"), "web"),
        (str(ROOT / "robots" / "ur5" / "ur5_upstream.urdf"), "robots/ur5"),
        (str(ROOT / "robots" / "ur5" / "LICENSE.upstream"), "robots/ur5"),
        (str(ROOT / "robots" / "ur5" / "meshes"), "robots/ur5/meshes"),
        (str(ROOT / "User Manual" / "URDF2DT_User_Manual.pdf"), "User Manual"),
        (str(ROOT / "LICENSE"), "."),
        (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
        *collect_data_files("collada"),
        *collect_data_files("trimesh"),
        (str(ICON), "."),
    ],
    hiddenimports=["app_bridge", "app_window", "xacro"],
    # casadi (234 MB) is for the research tools and uvicorn for development; the app uses neither.
    excludes=["casadi", "uvicorn", "tkinter", "PyQt5", "PyQt6", "IPython", "jupyter", "pyvista", "pyvistaqt", "vtk", "vtkmodules"],
    noarchive=False,
)
# PyInstaller's Qt hooks pull in most of Qt (3D, Charts, QML, Quick3D...). The window needs only the web
# view: keep the Qt DLLs it links to (worked out with PyInstaller's bindepend), English locale, no debug or
# devtools files. That takes the folder from about 730 MB to about 330 MB. On macOS and Linux the parts that
# nothing here links to are left out by name.
QT_KEEP = {f"Qt6{n}.dll" for n in (
    "Core", "Gui", "Network", "OpenGL", "Pdf", "Positioning", "PrintSupport", "Qml", "QmlMeta", "QmlModels",
    "QmlWorkerScript", "Quick", "QuickWidgets", "Svg", "WebChannel", "WebEngineCore", "WebEngineWidgets", "Widgets")}


QT_DROP = re.compile(r"(^|/)(libQt6|Qt)(3D|Quick3D|QuickControls2|QuickDialogs2|QuickTimeline|QuickEffects|QuickTest|QuickParticles|Charts|"
                     r"DataVisualization|Graphs|Multimedia|SpatialAudio|Designer|Test|Sql|Sensors|Bluetooth|Nfc|SerialPort|SerialBus|"
                     r"RemoteObjects|Scxml|StateMachine|TextToSpeech|VirtualKeyboard|WebView|Help|Labs|Location|WebSockets)[A-Za-z0-9]*([./]|$)")


def _wanted(dest: str) -> bool:
    path = dest.replace("\\", "/").replace("PySide6/Qt/", "PySide6/")  # Windows has no Qt folder in between
    if sys.platform != "win32" and QT_DROP.search(path):
        return False
    name = path.rsplit("/", 1)[-1]
    if not path.startswith("PySide6/"):
        return True
    # No TLS in Qt: the window never uses the network, and Qt's OpenSSL plugin made PyInstaller take
    # libssl/libcrypto from whatever is on PATH (Git's copy), which broke Python's _ssl at start-up.
    if path.startswith(("PySide6/qml/", "PySide6/plugins/qmltooling/", "PySide6/plugins/tls/")):
        return False
    if ".debug." in name or name.startswith("qtwebengine_devtools"):
        return False
    if path.startswith("PySide6/translations/"):
        return name == "en-US.pak"
    if name.startswith("Qt6") and name.endswith(".dll"):
        return name in QT_KEEP
    return True


a.binaries = [entry for entry in a.binaries if _wanted(entry[0])]  # noqa: F821
# _ssl.pyd must load the OpenSSL that ships with this Python; PyInstaller may have found another on PATH.
_python_dlls = Path(sys.base_prefix) / "DLLs"
a.binaries = [  # noqa: F821
    (dest, str(_python_dlls / dest), kind)
    if dest.lower().startswith(("libssl", "libcrypto")) and (_python_dlls / dest).is_file() else (dest, src, kind)
    for dest, src, kind in a.binaries  # noqa: F821
]
if sys.platform == "linux":
    # The user's graphics driver needs the system's own, newer copies of these; an older bundled one stops the window.
    SYSTEM_LIBS = ("libstdc++.so", "libgcc_s.so", "libgbm.so", "libdrm.so", "libwayland-", "libexpat.so")
    a.binaries = [entry for entry in a.binaries if not Path(entry[0]).name.startswith(SYSTEM_LIBS)]  # noqa: F821
a.datas = [entry for entry in a.datas if _wanted(entry[0])]  # noqa: F821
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
    icon=str(ICON) if sys.platform == "win32" else None,
    debug=False,
    strip=False,
    upx=False,
    console=False,  # a windowed app: closing the URDF2DT window stops it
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
if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821
        coll,
        name="URDF2DT.app",
        icon=str(draw_icon(Path(workpath) / "urdf2dt.png")),  # noqa: F821  (PyInstaller converts it to .icns)
        bundle_identifier="io.github.abdelrahman-288.urdf2dt",
        version=APP_VERSION,
        info_plist={
            "NSHighResolutionCapable": True,
            "CFBundleDocumentTypes": [{
                "CFBundleTypeName": "Robot description", "CFBundleTypeRole": "Viewer",
                "LSHandlerRank": "Alternate", "CFBundleTypeExtensions": ["urdf", "xacro"],
            }],
        },
    )
