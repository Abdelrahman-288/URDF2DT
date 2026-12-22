# Building URDF2DT

GitHub builds the setup files: `.github/workflows/release.yml` runs on every change to this folder, installs each
setup file on a clean Windows, macOS and Linux computer, and runs the app's self-test there.

## Release a version

1. Set `APP_VERSION` in `urdf2dt-core/urdf2dt/version.py` and `version` in `urdf2dt-web/package.json`.
2. Write `docs/releases/v<version>.md` (the text of the release page) and update `CHANGELOG.md`.
3. Push a tag `v<version>`. The workflow builds, tests and publishes the release with `SHA256SUMS`.
   The download page links to the newest release, so it needs no change.

## Build on your own computer

You need Python 3.12 with `requirements/py312-full.lock.txt`, Node.js 20 or later, and on Windows Inno Setup 6
for the setup program. From the repository root:

```powershell
.\.venv312\Scripts\python.exe urdf2dt-desktop\portable\build_portable.py      # dist\URDF2DT\, runs as it is
.\.venv312\Scripts\python.exe urdf2dt-desktop\portable\make_installers.py     # dist\installers\
.\dist\URDF2DT\URDF2DT.exe --self-test result.json                            # opens the sample, tries the engine
```

On macOS and Linux use `.venv312/bin/python` and `/` in the paths. A build only works on the system it was made on.
Start-up messages go to `urdf2dt.log` in the temp folder.

| File | System |
| --- | --- |
| `URDF2DT-windows-x64-setup.exe` | Windows 10 and 11: Start menu entry, `.urdf` double-click, uninstaller; no administrator needed |
| `URDF2DT-windows-x64-portable.zip` | Windows without installing |
| `URDF2DT-macos-arm64.dmg` | Macs with an Apple chip. No Intel version: MuJoCo has no build for Intel Macs any more |
| `URDF2DT-linux-x64.deb` | Ubuntu 22.04 or later, Debian 12 or later |
| `URDF2DT-linux-x64.tar.gz` | Other Linux systems |

## Code signing (not done)

Windows needs a certificate from a certificate authority, macOS an Apple Developer account (both cost money every
year). Until then Windows SmartScreen and macOS Gatekeeper show a warning the first time.

## Tauri files (unused)

`src-tauri/` and `sidecar/` are from an earlier plan. The app does not use them.
