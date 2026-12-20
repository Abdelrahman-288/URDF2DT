# URDF2DT rebuild progress

## 2026-12-20 — Phase 0 (Foundation), in progress and stopped at step 4

**Done**
- Baseline commit `93b2621` on branch `preserve/app-build-2026-11-15`: records the untracked project files, ignores `.venv-new/` and leaves out the `robots/youbot_description` clone (it has its own `.git`). No tracked file changed and nothing was deleted; `outputs/` is still in place.
- Existing test suite before any change with `.venv-new`: 407 passed.
- Reference snapshots for UR5 (`robots/ur5/ur5_serial.urdf`) and SCARA (`robots/scara/scara_rrpr.urdf`): DH rows, base and tool transforms, DH frames, DH FK, URDF FK and geometric Jacobians at four fixed joint sets. Test `tests/test_reference_snapshots.py`, tolerance 1e-12 absolute. Generator `tests/reference/generate_snapshots.py`.
- Current-app bugs from plan section 4c as strict expected-failures in `tests/test_current_app_bugs.py` (4 xfail).
- CI workflow `.github/workflows/tests.yml`: macOS (Python 3.12) added to the existing Ubuntu and Windows matrix. Not pushed and not run: no GitHub account name yet and the repository has an `origin` remote that was not added by this work.
- Empty layout created: `urdf2dt-core/` (model, kinematics, dynamics, simulation, collision, analysis, reports, storage), `urdf2dt-api/`, `urdf2dt-web/`, `urdf2dt-desktop/`. Each has a README only.
- Test result after these changes: 409 passed, 4 xfailed (`.venv-new`, Windows 11 only).

**Not done**
- Step 4: move the DH kernel into `urdf2dt-core/model/`. Stopped. `urdf2dt/dh/` (1,269 lines) imports `urdf2dt.kinematics`, `urdf2dt.config`, `urdf2dt._numeric`, `urdf2dt._transforms` and `urdf2dt.logging_config`, and 58 files import `urdf2dt.dh`. Moving it cleanly means also moving or re-homing those shared modules, which changes the package layout. Needs an owner decision.
- Panda reference: every Panda URDF in `robots/` is rejected by the v1 parser (branching hand links or mimic joints). A serial-only Panda would be a derived file; needs an owner decision.
- CI on macOS and Windows: not run (no push, no remote decision).
- Mypy step in CI was not run locally.

**Next (not started; phase 1 needs owner OK)**
- Owner decisions: DH kernel move strategy, Panda reference file, GitHub account name.

**Open questions**
- Which Panda reference to use (serial-only derived file, or drop Panda from phase 0).
- How to move the DH kernel while keeping `urdf2dt.dh` working for the 58 importers.
- Whether to commit the phase 0 changes to `preserve/app-build-2026-11-15` or a new branch.
