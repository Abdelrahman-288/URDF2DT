# Third-party notices

URDF2DT 1.1.0 uses the packages and files listed here. Versions are the ones in
`requirements/py312-full.lock.txt` and `urdf2dt-web/package.json`. Licence names are taken from
each package's own metadata. When you upgrade a pin, check its licence again.

## Engines and libraries in the application

| Component | Version | Licence | Used for |
| --- | --- | --- | --- |
| MuJoCo | 4.2.0 | Apache-2.0 | Collision distances, and cross-check of the dynamics |
| three.js | 0.170.0 | MIT | 3D viewport in the web interface (bundled in the web build) |
| numpy | 2.5.5 | BSD-3-Clause (and bundled components, see the package) | Kinematics and dynamics arithmetic |
| SciPy | 1.18.1 | BSD-3-Clause | Numerical routines |
| certifi | 2026.11.20 | MPL-2.0 | Certificates for the optional check for a new version |
| SymPy | 1.14.0 | BSD-3-Clause | Symbolic forms (not in the 1.0 user path) |
| CasADi | 3.8.2 | LGPL-3.0-or-later | Optional symbolic and optimisation tools in the core ; not in the setup files |
| Matplotlib | 3.11.2 | Matplotlib licence (PSF-style, permissive) | PDF reports (text pages); the DejaVu Sans Mono font is included with it and is free to use |
| Qt and PySide6 (with Qt WebEngine, which contains Chromium) | 6.12.1 | LGPL-3.0; Chromium parts under BSD and other licences, listed at https://doc.qt.io/qt-6/qtwebengine-licensing.html | The app window. Shipped as separate library files that you may replace; sources at https://download.qt.io |
| trimesh | 5.2.5 | MIT | Reading part shapes |
| pycollada | 0.9.3 | BSD-3-Clause | Reading `.dae` parts |
| xacro | 2.2.0 | BSD-3-Clause | Opening `.xacro` files |
| Pillow | 13.0.0 | MIT-CMU | Images in PDF reports, and the app icon |
| FastAPI | 0.168.3 | MIT | The robot engine's requests, inside the app |
| Starlette | 1.11.2 | BSD-3-Clause | Used by FastAPI |
| Uvicorn | 0.58.0 | BSD-3-Clause | Development only; not in the setup files |
| HTTPX | 0.29.0 | BSD-3-Clause | API tests |
| Pydantic | 2.14.4 | MIT | Request checks in the API |
| PyYAML | 6.0.5 | MIT | Configuration files |
| defusedxml | 0.7.1 | PSF-2.0 | Safe reading of URDF XML |
| jsonschema | 4.26.0 | MIT | Schema checks of stored files |

## Web interface build tools (not shipped; the build output is shipped)

| Component | Version | Licence |
| --- | --- | --- |
| Vite | 6.3.5 | MIT |
| TypeScript | 5.8.3 | Apache-2.0 |
| Vitest | 3.1.4 | MIT |
| jsdom | 26.1.0 | MIT |

## Packaging tool (used to build the portable app; the bootloader is part of the output)

| Component | Version | Licence |
| --- | --- | --- |
| PyInstaller | 6.22.3 | GPL-2.0-or-later with the bootloader exception, which allows use in closed-source apps |

## Robot model files

| Files | Source | Licence |
| --- | --- | --- |
| `robots/ur5/` (`ur5_serial.urdf`, `ur5_upstream.urdf`, meshes) | Universal Robots description, taken from the ankurhanda/robot-assets collection | BSD-3-Clause, as in `robots/ur5/LICENSE.upstream` |
| `robots/panda/panda_serial.urdf` and `robots/franka_panda/` | Franka Emika description, taken from the ankurhanda/robot-assets collection | Collision parts: Apache-2.0 (the ten files are identical to those in `frankarobotics/franka_ros`, checked by hash). **Visual parts and the URDF: licence not established** (the files match nothing in that repository), so the Panda is not in the setup files. |
| Other folders under `robots/` | Various | Each folder carries its own licence or source file. Only the UR5 is in the setup files. |

## Not bundled

- Pinocchio (BSD-2-Clause): only the comparison job on GitHub uses it.
- Tauri and Rust (planned for a later desktop shell; not built for 1.0).
