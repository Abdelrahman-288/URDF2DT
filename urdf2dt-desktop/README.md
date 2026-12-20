# urdf2dt-desktop

Tauri shell for the offline app (plan section 2: a Tauri window around the web UI; the Python server ships as a sidecar).

**Status (20 Dec 2026): files written, not built.** The Rust toolchain could not be installed: the install of `rustup` was refused by the permission system, so `cargo` is not on this computer. Nothing here has been compiled. See `BUILD.md` for the steps and what is still open.

What is here:

- `src-tauri/`: Tauri 2 project. `lib.rs` starts the API sidecar on a free 127.0.0.1 port, waits until it answers, opens the web UI in a window (1280 x 800, minimum 1024 x 700) and stops the sidecar on exit. `tauri.conf.json` bundles the built web UI and the UR5 sample as resources. `capabilities/default.json` allows only the sidecar and the local UI URL.
- `sidecar/urdf2dt_api.spec`: PyInstaller spec for `python -m urdf2dt_api` (no console window).

Not done: icons (`icons/icon.png` is referenced but not created), the first Rust build, signing (phase 6).
