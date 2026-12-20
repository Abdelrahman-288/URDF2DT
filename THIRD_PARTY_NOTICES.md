# Third-party notices

URDF2DT 1.0.0 uses the packages and files listed here. Versions are the ones in
`requirements/py312-full.lock.txt` and `urdf2dt-web/package.json`. Licence names are taken from
each package's own metadata. When you upgrade a pin, check its licence again.

## Engines and libraries in the application

| Component | Version | Licence | Used for |
| --- | --- | --- | --- |
| MuJoCo | 4.2.0 | Apache-2.0 | Cross-check of the dynamics (inverse dynamics, mass matrix, gravity) |
| three.js | 0.170.0 | MIT | 3D viewport in the web interface (bundled in the web build) |
| numpy | 2.5.5 | BSD-3-Clause (and bundled components, see the package) | Kinematics and dynamics arithmetic |
| SciPy | 1.18.1 | BSD-3-Clause | Numerical routines |
| SymPy | 1.14.0 | BSD-3-Clause | Symbolic forms (not in the 1.0 user path) |
| CasADi | 3.8.2 | LGPL-3.0-or-later | Optional symbolic and optimisation tools in the core (not needed for the 1.0 screens) |
| Matplotlib | 3.11.2 | Matplotlib licence (PSF-style, permissive) | PDF reports (text pages); the DejaVu Sans Mono font is included with it and is free to use |
| FastAPI | 0.168.3 | MIT | The local API |
| Starlette | 1.11.2 | BSD-3-Clause | Static serving of the web interface (used by FastAPI) |
| Uvicorn | 0.58.0 | BSD-3-Clause | Runs the local API on 127.0.0.1 |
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
| PyInstaller | 6.22.3 (pending: see BUILD.md) | GPL-2.0-or-later with the bootloader exception, which allows use in closed-source apps |

## Robot model files

| Files | Source | Licence |
| --- | --- | --- |
| `robots/ur5/` (`ur5_serial.urdf`, `ur5_upstream.urdf`, meshes) | Universal Robots description, taken from the ankurhanda/robot-assets collection | BSD-3-Clause, as in `robots/ur5/LICENSE.upstream` |
| `robots/panda/panda_serial.urdf` (derived from `robots/franka_panda/panda.urdf`, with its meshes) | Franka Emika description, taken from the ankurhanda/robot-assets collection | **Not stated in the files.** The upstream terms must be checked before a public release. |
| Other folders under `robots/` | Various | Each folder carries its own licence or source file. Only the UR5 and Panda are in the 1.0 sample set. |

## Not bundled

- Pinocchio (optional cross-check in the tests; not installed on Windows).
- The Qt libraries of the 0.4 application (`PySide6`, in the `desktop` extra only).
- Tauri and Rust (planned for a later desktop shell; not built for 1.0).
