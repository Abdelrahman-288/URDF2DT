# Building the desktop app (phase 5, step 5)

Run every command from the repository root unless it says otherwise. PowerShell on Windows; the same steps work on macOS and Linux with the matching paths.

## Status

Blocked on the Rust install. `rustup-init` was refused by the permission system on 20 Dec 2026 (the command was `rustup-init -y --default-toolchain stable --profile minimal`, downloaded from `static.rust-lang.org`). Nothing was retried. The steps below are for when the owner approves the install.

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

- Icons: the owner's app icon (1024 px PNG).
- PyInstaller version and whether it goes into the lock (it needs a lock change, so owner approval).
- Code signing for Windows and macOS (phase 6).
- Not verified: `cargo check`, the sidecar start-up on this computer, and the window opening. The Rust code was written against the Tauri 2 API from memory and has not been compiled.
