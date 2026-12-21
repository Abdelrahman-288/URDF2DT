# Building URDF2DT

Run every command from the repository root unless it says otherwise. The examples are for PowerShell on Windows.

## Portable app (Windows, 1.0)

The portable app is a folder that runs the local API and shows the built web interface in its own
window (Qt WebEngine), with a loading screen while it starts. It needs no Python on the user's computer.

Requirements on the build computer: Python 3.12 with the locked packages (`requirements/py312-full.lock.txt`),
Node.js 20 or later, and PyInstaller.

**PyInstaller status (1.0 build):** not installed yet. The install was refused by the permission
system in the build session, so no executable has been built or smoke-tested. The version to lock is
PyInstaller 6.22.3 with its dependencies (altgraph 0.17.5, macholib 1.16.4 on macOS, pefile 2024.8.26
on Windows, pyinstaller-hooks-contrib 2026.11, pywin32-ctypes 0.2.3 on Windows, setuptools 84.2.1).
Once the owner approves the install, the lock change is the one prepared in the build session
(`requirements/py312-full.lock.txt` plus `pyinstaller` in `requirements/py312-full.in`), then:

```powershell
.\.venv312\Scripts\python.exe -m pip install pyinstaller==6.22.3
```

Build:

```powershell
.\.venv312\Scripts\python.exe urdf2dt-desktop\portable\build_portable.py
```

The script runs `npm ci` (first time) and `npm run build` in `urdf2dt-web`, then PyInstaller with
`urdf2dt-desktop\portable\urdf2dt_portable.spec`, and writes:

- `dist\URDF2DT\` the folder (the executable is `URDF2DT.exe`),
- `dist\URDF2DT-<version>-windows-x64.zip` the zip,
- `dist\SHA256SUMS` the checksum of the zip, in the form `sha256sum -c` reads.

Check the zip before you publish it:

```powershell
Get-FileHash dist\URDF2DT-1.0.0-dev-windows-x64.zip -Algorithm SHA256
```

Smoke test: unzip, run `URDF2DT.exe`, check that the loading screen and then the URDF2DT window appear,
that `http://127.0.0.1:8765/api/health` answers `"status":"ok"`, and that closing the window ends the
process. Start-up messages go to `urdf2dt.log` in the temp folder (the window has no console).

The launcher can also run from source, without PyInstaller, to test the same code path:

```powershell
.\.venv312\Scripts\python.exe urdf2dt-desktop\portable\launcher.py
```

The spec keeps matplotlib, because PDF reports use it. It excludes the Qt, Jupyter and IPython
packages. The size of the folder has not been measured yet.

### macOS and Linux (untested)

These steps are written from the Windows build and have not been run. Treat them as a plan.

```bash
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements/py312-full.lock.txt
.venv312/bin/python -m pip install pyinstaller==6.22.3
(cd urdf2dt-web && npm ci && npm run build)
.venv312/bin/python urdf2dt-desktop/portable/build_portable.py --skip-web
```

The zip name ends in `macos-arm64` (or `macos-x64`) or `linux-x64`. On macOS the app is not signed,
so Gatekeeper will refuse it until it is signed and notarised; that is a release task, not a build one.
The file format of the output (a folder with an executable) is the same on both systems, but no one has
run it there yet.

## Tauri desktop shell (not built: Rust is not installed)

The Tauri shell is kept for later. It starts the same API as a sidecar. Nothing below has run.

## 1. Rust and the Windows build tools

Owner approval needed. Then:

```powershell
winget install --id Rustlang.Rustup -e
rustup default stable-x86_64-pc-windows-msvc
```

The MSVC target also needs the Visual Studio Build Tools with the "Desktop development with C++" workload (provides `link.exe`).

## 2. Tauri CLI and icons

```powershell
cargo install tauri-cli --version "^2" --locked
cargo tauri icon path\to\app-icon-1024.png      # writes urdf2dt-desktop\src-tauri\icons
```

## 3. Web UI build

```powershell
cd urdf2dt-web
npm install
npm run build          # writes urdf2dt-web\dist
cd ..
```

## 4. API sidecar

PyInstaller is not in the lock file yet (adding it needs owner approval). Then:

```powershell
.venv312\Scripts\pip install pyinstaller==<version to choose>
.venv312\Scripts\pyinstaller urdf2dt-desktop\sidecar\urdf2dt_api.spec --noconfirm --distpath urdf2dt-desktop\src-tauri\binaries
Rename-Item urdf2dt-desktop\src-tauri\binaries\urdf2dt-api.exe urdf2dt-api-x86_64-pc-windows-msvc.exe
```

Tauri expects the sidecar name with the host triple. On macOS the name is `urdf2dt-api-aarch64-apple-darwin` (or `x86_64-apple-darwin`); on Linux `urdf2dt-api-x86_64-unknown-linux-gnu`.

## 5. Desktop build

```powershell
cd urdf2dt-desktop\src-tauri
cargo tauri build
```

`cargo tauri build` runs the web build again (`beforeBuildCommand`) and bundles the web UI and the UR5 sample as resources.

## Open questions

- Install approval for PyInstaller (see above). Without it no portable build can be made.
- The Panda model's licence (see THIRD_PARTY_NOTICES.md) must be settled before a public release.
- Windows code signing and macOS notarisation (release work).

- Icons: the owner's app icon (1024 px PNG).
- PyInstaller version and whether it goes into the lock (it needs a lock change, so owner approval).
- Code signing for Windows and macOS (phase 6).
- Not verified: `cargo check`, the sidecar start-up on this computer, and the window opening. The Rust code was written against the Tauri 2 API from memory and has not been compiled.
