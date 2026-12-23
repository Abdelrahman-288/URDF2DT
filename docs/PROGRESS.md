# URDF2DT rebuild progress

## Phase 1 — step 1: clean environment (done)

- New environment `.venv312` (Python 3.12.13, created with `uv venv`). Only link: `__editable__.urdf2dt-0.1.0.pth` pointing at `urdf2dt-core/`. No `.pth` into the old `.venv`.
- Lock: `requirements/py312-full.lock.txt`, generated from `requirements/py312-full.in` (`.[dev,research,desktop,ui]`, `ipywidgets`, `pythreejs`) with `uv pip compile --universal --python-version 3.12`. 549 lines.
- Switched: CI (`.github/workflows/tests.yml`; 3.12 jobs install the lock, the 3.10 job stays unlocked), `.vscode/settings.json`, README development section, `.gitignore` (`.venv312/`), CONTRIBUTING "Environment" section.
- Not deleted: `.venv`, `.venv-new`, `requirements-windows-py312.lock.txt` and the other older lock files.
- Test result in `.venv312`: 411 passed, 4 xfailed. Reference snapshots pass at 1e-12 (part of the suite).
- Not verified: the lock on Ubuntu and macOS (CI has not run; nothing pushed).
- Installs: all lock packages installed into `.venv312` (approved); `uv` 0.11.7 was already on this machine.

## Phase 1 — step 2: kinematic tree model (done)

- New `urdf2dt/model/tree.py`: `KinematicTree` (links, joints, roots, actuated joints, `children`, `parent_joint`, `path`, `serial_document`), `TreeJoint` (wraps the same normalized `ValidatedJoint` the serial validator uses, plus `Mimic`), `URDFTreeError`. Placed inside the package, not at top-level `urdf2dt-core/model/` (that folder now only holds a pointer README), so the import name and packaging are unchanged.
- New `urdf2dt/parser/urdf_tree.py`: `load_tree` accepts branches, several roots, fixed joints and mimic joints. Same XML security rules as `validate_urdf`. Unknown joint children and top-level elements are warnings.
- `urdf_validator._joint` got a `tree=True` flag (keeps `<mimic>`, warns instead of erroring on unknown children). The serial validator's behavior is unchanged; it still rejects branches and mimic joints.
- `serial_document(base, tip)` reads a serial chain out of the tree; mimic joints on the path are rejected. The DH kernel (`StandardDHSolver`, `SerialURDFParser`) is untouched.
- Tests: `tests/test_kinematic_tree.py` (20 tests). Serial chains from UR5, SCARA and `panda_serial` equal `validate_urdf`'s document exactly and give the same DH rows and base/tool transforms (tolerance 0). The full `robots/franka_panda/panda.urdf` (world root, 14 links, 13 joints, hand branch, end-effector branch) loads as a tree; its arm chain `world -> panda_link8` gives the same DH rows as `panda_serial.urdf` (tolerance 0). Synthetic tests cover branches, fixed joints, mimic joints, two roots, cycles, two parents, bad mimic references and XML entities.
- Test result in `.venv312`: 431 passed, 4 xfailed (411 before + 20 new). Snapshots unchanged. `mypy` clean.
- Not in this step: the full Panda's `<mimic>`-free finger joints are plain prismatic joints in this file (no mimic in `robots/`), so the mimic path is covered by synthetic tests only.
- Commit: `c2ce776`.

## Phase 1 — step 3: robust import (partial: xacro not done)

- New `urdf2dt/parser/urdf_import.py`: `import_robot(path) -> ImportResult` with status pass / warn / fail. Meshes are resolved with the existing `resolve_mesh` (`package://`, relative, `file://`). Mesh formats STL, DAE, OBJ are accepted; others warn. A missing mesh warns (`mesh_not_found`). Ignored link children warn once per tag.
- Tree-mode leniency (only `load_tree`; the serial validator is unchanged): unknown attributes warn; zero axis on a fixed joint is ignored; unknown joint types (floating, planar) are skipped with a warning and their child becomes a root; missing limits on revolute or prismatic joints warn and load unlimited; mimic joints that follow a skipped joint warn and become free; a format version other than 1.0 warns.
- Tests: `tests/test_robot_import.py` imports every `.urdf` under `robots/` (310 files; the nested `youbot_description` repository is skipped) and writes `docs/import_report.md`. Synthetic tests cover mesh warnings, skipped joints, missing limits, ignored elements, fatal structure and missing files.
- Result (310 files): **pass 144, warn 152, fail 14**. The fails are real structural or syntax faults (missing links or names, duplicate names, malformed XML, invalid limits or numbers, no links) and one file with unexpanded xacro. Most warnings are `ignored_extensions` (Gazebo/transmission blocks, 106 files).
- Test result in `.venv312`: 754 passed, 4 xfailed; snapshots unchanged; `mypy` clean.
- **Not done: xacro expansion.** The `xacro` package install and the lock change were blocked by the auto-mode permission check, so nothing was installed and the lock was not changed. Files with xacro macros or `${...}` fail with `unexpanded_xacro` or `invalid_number`. Expansion needs: `xacro` in `requirements/py312-full.in` and the lock recompiled, plus a decision on security. xacro evaluates `${...}` expressions as Python, so expanding an untrusted file runs its code; this needs a subprocess or an explicit trust choice before it is on by default.
- Mesh bodies are not parsed (only existence and format are checked).
- Commit: `2749d4c`.

## Phase 1 — step 4: public Python API (done)

- New `urdf2dt/api.py`: `open_robot(source, base=None, tip=None, config=None) -> Robot`. The `Robot` has `name`, `source_path`, `tree`, `chain`, `model`, `warnings`, `dof`, `joint_names`, `dh_table()`, `fk(q)` (Standard DH, numpy 4x4), `fk_urdf(q)` (URDF joint origins), `jacobian(q)` (numpy 6 x dof). Tip defaults to the single leaf below the root; with several leaves, the error lists them.
- `urdf2dt/__init__.py` now exports `open_robot`, `Robot`, `import_robot`, `ImportResult`, `KinematicTree`, `TreeJoint`, `Mimic`, `URDFTreeError`. The package still imports no UI code.
- Example: `examples/api_quickstart.py` (UR5 DH table, FK, Jacobian, full Panda arm chain).
- Tests: `tests/test_public_api.py` (31 + 1 example run). DH table equals the pipeline rows exactly (tolerance 0). DH and URDF FK agree to 1e-9. Jacobian linear rows match central finite differences (step 1e-6, tolerance 1e-7). Bad `q` lengths raise `ValueError`.
- Test result in `.venv312`: 786 passed, 4 xfailed; snapshots unchanged; `mypy` clean.
- Commit: `4026b27`.

## Phase 1 — step 5: SQLite library and migration from JSON/ZIP projects (done)

- New `urdf2dt/storage/`: `schema.py` (ordered migrations; migration 1 creates `schema_migrations`, `blobs`, `robots`, `models`, `sessions`, `session_files`, `validation_runs`, `reports`), `store.py` (`ProjectStore`), `legacy.py` (`import_legacy_project`, `export_legacy_project`), `errors.py`.
- Models are immutable: `models` rows cannot be updated or deleted (triggers). A model is `source` or `presentation` (the presentation is the project's `robot.urdf`); the same content of the same kind returns the same version. Every file is stored once by SHA-256 in `blobs`; `get` re-checks the hash.
- Migration reads a project folder, a `project.json` or a portable ZIP through the app's own reader, `prepare_project`. Only projects the app accepts enter the library; a ZIP with path traversal is refused before extraction. Export writes a folder that `prepare_project` reads again.
- Tests: `tests/test_project_library.py` (14). Covers migration once and idempotence, a newer schema refused, a failed migration rolling back, immutability, content dedupe, session-robot ownership, validation runs and reports, file hashes, folder round trip (`project.json` equal as parsed JSON, tolerance 0; source and robot bytes equal), ZIP import, unsafe ZIP refused, invalid project refused with nothing written, export refused for a non-empty folder. The fixture is a UR5 project with all six frames accepted, so events are real.
- Not covered: legacy projects with meshes, textures or overrides (the fixture has none); `session.json` DH archives from `export/persistence.py` are not migrated; the app is not yet switched to the library (phase 5).
- Test result in `.venv312`: 800 passed, 4 xfailed (snapshots included); `mypy` clean.

## 2026-12-20 — Phase 0 (Foundation): done, with the caveats below

**Done**
- Baseline commit `93b2621` on branch `preserve/app-build-2026-11-15`: records the untracked project files, ignores `.venv-new/`, and leaves out the `robots/youbot_description` clone (it has its own `.git`). No tracked file changed and nothing was deleted.
- Reference snapshots (`tests/reference/snapshots/`) for UR5 (`robots/ur5/ur5_serial.urdf`), SCARA (`robots/scara/scara_rrpr.urdf`) and Panda (`robots/panda/panda_serial.urdf`): DH rows, base and tool transforms, DH frames, DH and URDF forward kinematics, and geometric Jacobians at four fixed joint sets. Tests in `tests/test_reference_snapshots.py` compare at 1e-12 absolute. Generator: `tests/reference/generate_snapshots.py`.
- Panda reference: a serial-only derived file, `robots/panda/panda_serial.urdf`. It runs from world to the flange (`panda_link8`) with 7 joints. The hand, fingers, `end_effector_frame` branch and its gazebo block are removed; a header names the source. Meshes are referenced in `robots/franka_panda/meshes`, not copied. The original Panda URDFs are still rejected by the v1 parser.
- Package move: the whole `urdf2dt/` package now lives at `urdf2dt-core/urdf2dt/` (`git mv`), with the import name unchanged, so the 58 importers did not change. Path lookups that counted from the package were fixed (runtime assets, git provenance, the manual on the welcome page, and the code fingerprint in `research/ablations.py`). `pyproject.toml`, the Windows PyInstaller spec, `app.py`, five scripts and one test were updated. The Qt UI moved with the package and stays legacy until phase 5. `mypy` is clean on the moved package.
- The editable link for `.venv-new` (`Lib/site-packages/urdf2dt_source.pth`) now points at `urdf2dt-core`. This is an environment file, not in git; no package was installed.
- Current-app bugs from plan section 4c as strict expected failures in `tests/test_current_app_bugs.py` (4 xfail). Each xfail is limited to the failure expected today.
- CI workflow `.github/workflows/tests.yml`: macOS (Python 3.12) added to the Ubuntu and Windows matrix.
- Empty layout created: `urdf2dt-core/` (model, kinematics, dynamics, simulation, collision, analysis, reports, storage), `urdf2dt-api/`, `urdf2dt-web/`, `urdf2dt-desktop/`. Each has a README only.
- Cleanup proposal (step 7): `outputs/tmp` is 28.7 GB (28,708,001,350 bytes) and is the only large leftover. The rest of `outputs` is about 5 MB. `.venv` (1.92 GB) stays because `.venv-new` links to it. Nothing more was deleted.

**Test result**: 411 passed, 4 xfailed with `.venv-new` on Windows 11 (407 passed before the work started, plus 3 snapshot tests for UR5, SCARA and Panda and 1 Panda structure test).

**Caveats, not blocking phase 0 completion**
- `outputs/tmp` (28.7 GB) is still in place. The Recycle Bin on D: is capped at 34,211 MB, so it cannot be moved there in one go. A permanent delete needs the owner's explicit approval.
- CI is untested on all three systems. Nothing was pushed, and the repository has an `origin` remote that this work did not add. The GitHub account name is still to be given.
- The Windows application in `Windows Application/` was not rebuilt from the moved package.
- Docs and README still mention the old `urdf2dt/` folder in places; not updated in phase 0.

**Next**: phase 1 (storage and project model) waits for the owner's OK.

**Open questions**
- Permanent delete of `outputs/tmp`: approve or keep.
- GitHub account name, and whether to push phase 0 for CI.
- Whether to keep the baseline and phase-0 commits on `preserve/app-build-2026-11-15` or move them to a new branch.

## Phase 2 — step 1: inverse kinematics (done)

- New `urdf2dt/ik/`: `IKBackend` adapter interface and a registry (`get_backend`). The built-in `numeric` backend is `solve_numeric` in `ik/numeric.py`: batched Levenberg-Marquardt, all random restarts run together as one batch, damping adapted per restart, joint limits applied by clipping, deterministic (`IKOptions.seed`).
- `Robot.ik(target, seed=None, *, backend="numeric", options=None)` returns `IKResult` (`status` solved or unreachable, distinct solutions sorted by joint-space distance from the seed, errors of the nearest or closest attempt, a reason). An unreachable target does not raise. `Robot.joint_limits` gives (lower, upper) per coordinate; -inf/inf for continuous joints.
- `IKOptions(position_only=True)` solves position only (3 rows). It is needed for the planar 2R closed-form check; a planar arm cannot match an arbitrary 6-D orientation.
- New `urdf2dt/batch_kinematics.py`: DH FK and geometric Jacobian for a whole batch of q (N x dof), the same equations as the scalar code.
- Deviation from plan section 3: the plan names `kinematics/`, but `urdf2dt/kinematics.py` is an existing module (58 importers). IK lives in `urdf2dt/ik/` instead. Renaming would touch every importer; not done.
- Orientation error uses atan2 on the skew part. arccos of the trace stalled at about 1.5e-8 rad near zero angle (found by SCARA tests).
- Tests: `tests/test_inverse_kinematics.py` (33). Batched FK and Jacobian equal the scalar code at 1e-12. FK then IK returns the pose at 1e-6 m and 1e-6 rad (UR5, SCARA, Panda serial). Panda: solutions are within limits, distinct, and sorted by distance from the seed. Planar 2R equals the closed form at 1e-7 rad (both elbows, seed ranking, a limit that removes one elbow, unreachable target).
- Test result in `.venv312`: 833 passed, 4 xfailed (800 + 33); snapshots unchanged; `mypy` clean.

## Phase 2 — step 2: manipulability and singularity (done)

- New `urdf2dt/analysis/manipulability.py`: `manipulability(J)` gives Yoshikawa w, condition number sigma_max / sigma_min (inf at sigma_min = 0), the smallest singular value and a singular flag. The flag is `sigma_min < SINGULAR_THRESHOLD = 1e-3`. The threshold is on the 6 x n Jacobian, whose rows mix metres and radians; this is stated in the module docstring. For fewer joints than 6 (SCARA), w is the product of the n singular values, which equals sqrt(det(J^T J)).
- `Robot.manipulability(q)` returns `Manipulability`. `manipulability_batch` does the same for (N, 6, n) stacks.
- Tests: `tests/test_manipulability.py` (11). Yoshikawa equals sqrt(det(J J^T)) at 1e-9 relative (UR5). SCARA equals sqrt(det(J^T J)) at 1e-9. Planar 2R equals the closed form l1 sqrt(1 + (l2 sin q2)^2) at 1e-9 for five q2. The UR5 wrist singularity (wrist-2 at zero) is flagged; a generic pose is not. The batch equals the single pose at 1e-12.
- Note for the record: a planar 2R arm's 6-row Jacobian never loses rank (the angular z row keeps it full rank), so the planar singularities are position-only; the test uses the 6-row case.

## Phase 2 — step 3: workspace sampling (done)

- New `urdf2dt/analysis/workspace.py`: `sample_workspace(model, lower, upper, count, seed, batch_size)` draws joint vectors uniformly within the limits (continuous joints: [-pi, pi]) and evaluates them in batches with the vectorized kernel. `WorkspaceSample` holds joints, tool points (base frame, m), manipulability, smallest singular value and the singular flag. `to_npz_bytes` / `from_npz_bytes` give a compressed `.npz`.
- `Robot.sample_workspace(count, seed=0, batch_size=20000)`. Storage: `ProjectStore.add_report(model_id, "workspace-npz", sample.to_npz_bytes())`. No schema change.
- Timing (UR5, 100,000 samples, this machine, two runs): 1.33 s and 1.63 s. The benchmark test (`pytest -m benchmark`) asserts under 10 s and prints the time; the bound is loose on purpose for slow CI runners.
- Tests: `tests/test_workspace.py` (8): batched points and manipulability equal the scalar code (1e-12), samples lie in the limits, reach bound (1.2 m for UR5), same seed gives the same samples whatever the batch size, unlimited joints on [-pi, pi], invalid input refused, and a stored sample reloads bit-equal from the library. `tests/test_benchmark_workspace.py` (1, marker `benchmark`).
- The `benchmark` marker is registered in `pyproject.toml`.
- Test result in `.venv312`: 852 passed, 4 xfailed (with benchmarks); snapshots unchanged; `mypy` clean.

## Phase 2 — step 4a: property checks (done)

- `tests/test_kinematics_properties.py` (15): the Jacobian (all 6 rows) equals central differences of `fk_urdf` on UR5, SCARA and Panda serial, step 1e-6, absolute tolerance 1e-7 per entry. Standard-DH FK equals the URDF FK at 30 random configurations per robot, absolute tolerance 1e-9.
- FK then IK returns the pose (1e-6 m, 1e-6 rad) and the closed-form planar 2R check are in `tests/test_inverse_kinematics.py` (step 1).

## Phase 2 — step 5: Pinocchio cross-check (partial: not installed, test skipped)

- Install attempt: `uv pip install pin` into `.venv312` failed. `pin` 3.4.0 (the version uv chose) has no Windows wheel, so it built from source and the CMake build failed. A wheel-only check shows `pin` 3.7.0 has wheels only for Linux x86_64 and aarch64 and macOS, not Windows. Nothing was installed and no build tools were added.
- `requirements/py312-full.in` and the lock are NOT changed. Adding `pin` now would make the Windows job of `pip install -r requirements/py312-full.lock.txt` fail. A marker such as `pin; sys_platform != "win32"` would fit Linux and macOS, but that lock was not verified here, so it is left for a run on those systems.
- `tests/test_pinocchio_crosscheck.py` is written and skips with `pytest.importorskip("pinocchio")` when the package is missing. It compares the tool pose (fk_urdf) and the 6 x n Jacobian with Pinocchio for UR5, SCARA and Panda serial at 1e-9 absolute, at 10 random configurations each. Pinocchio's continuous joints (cos, sin) are mapped. **The test has not been run**: it needs `pin` installed.
- Pinocchio optional IK backend: not built (depends on the same install).

## Phase 2 — step 6: benchmark group in CI (done)

- `pytest -m benchmark` selects 41 tests: the property checks (`test_kinematics_properties.py`), the planar 2R closed forms and FK-then-IK round trips (`test_inverse_kinematics.py`), the Yoshikawa closed forms (`test_manipulability.py`), the 100,000-sample UR5 workspace timing (`test_benchmark_workspace.py`) and the Pinocchio cross-check (skipped here).
- `.github/workflows/tests.yml`: the main step runs `-m "not benchmark"`, so each test runs once in CI; a new step runs `-m benchmark -s` and writes `benchmark-results.xml`, which is uploaded with the test results. The workspace time is printed in that step's log.
- Result here: benchmark group 41 passed, 1 skipped (Pinocchio); non-benchmark group 826 passed, 1 skipped, 4 xfailed. Full suite (both groups) 867 passed, 1 skipped, 4 xfailed.
- Not verified on Ubuntu or macOS (CI has not run; nothing pushed).

## Phase 3 — dynamics (step 0 to step 5)

**Step 0: reference data (chosen before code, plan 4f.3)**
- Closed form, two-link planar arm: Spong, Hutchinson and Vidyasagar, *Robot Modeling and Control* (2006), two-link planar example in the Lagrangian dynamics chapter. Section number not checked offline. Used in `tests/test_dynamics_planar.py` at 1e-10 N m.
- UR5 masses and centres of mass: Universal Robots, "DH Parameters for calculations of kinematics and dynamics" (article last modified 4 Oct 2018). UR5 links 1 to 6: 3.7, 8.393, 2.33, 1.219, 1.219, 0.1879 kg, with the CoM offsets in the joint frame. **The article gives no inertia tensor for UR5** (its inertia tables cover UR3e, UR5e, UR7e, UR8 Long, UR10e and larger).
- UR5 inertia tensors: Politecnico di Torino thesis "Dynamic parameters identification of a UR5" (tesi.pdf, webthesis.biblio.polito.it/15519), Table 2.4, the link inertia matrices. Masses and COMs are Table 2.3 (same numbers as the article). **The tensors are cylinder-model estimates, not measurements** (the thesis says they are evaluated "with good approximation" as cylinders of varying density, citing a reference it does not name in that section). Table 2.4 prints link 5 zz as 0.009 and link 4 zz as 0.0.0009; 0.0009 is used for both (0.009 breaks the triangle inequality). Tensors are about the centre of mass (thesis eq. on p. 'IGi').
- Frame mapping: the thesis gives COMs and tensors in the UR default DH frames (article DH, base rotated by Rz(pi) to match the URDF). The map M_i = inv(URDF_i) Rz(pi) DH_i is constant in q (checked to 1e-16 for all six links; the article DH rows give the same rotations as the project's DH model in `outputs/releases/stage21-rc1/ur5/session/dh_model.json`). COM and tensor are mapped with M_i (`_ur5_link_inertials` in the test). Earlier, the article COMs were put into the URDF frames unmapped; the mapped COMs now differ (e.g. upper arm (0, -0.0225, 0.2125) m instead of (0.2125, 0, 0.1134) m).
- Not verified: the thesis's own frame convention beyond the DH frame, and the article-vs-URDF offsets (the URDF has 25 mm offsets in links 2 and 3 relative to the article DH; the rotations agree exactly, the translations are taken at q = 0 only).
- Other UR5 sources checked: the UR article (masses, COM, no tensors); the UTS mirror of `ur5.urdf.xacro` (placeholder inertias ixx = 1.0); the ROS 2 and ROS 1 description files (404 at the paths tried). Clochiatti et al. (2024) and Gnad et al. (2026) are for other UR models or were not read.
- Panda: the inertial values in `robots/panda/panda_serial.urdf` (Franka's URDF). The source identification paper is not checked here.
- Deviation from plan section 3: the dynamics code lives in `urdf2dt/dynamics/` inside the package (like `ik/`), not in the top-level `urdf2dt-core/dynamics/` README folder.

**Step 1: inertial data from the tree (done)**
- `urdf2dt/dynamics/inertia.py`: `read_inertial` (mass, centre of mass and inertia in the link frame, with the URDF inertial origin rotation applied) and `check_inertia`. Missing, non-numeric, negative, zero or non-physical inertia gives a warning code and is used as zero. Codes: `inertial_missing`, `inertial_invalid_number`, `mass_negative`, `mass_zero`, `inertia_zero`, `inertia_asymmetric`, `inertia_not_positive_definite`, `inertia_triangle_violated`.
- `KinematicTree.inertials` and `inertia_of(link)` carry the parsed data. Loading a URDF never fails on inertia. `Robot.inertia_issues()` reports on the chain's links only, so the phase 1 import counts are unchanged.
- Tests: `tests/test_inertia_data.py` (10).

**Step 2: our numpy reference (done)**
- `urdf2dt/dynamics/serial.py`: recursive Newton-Euler over the serial chain from the tree (world coordinates, base frame). Fixed joints are zero-DOF links. Mass matrix by RNEA column by column; gravity is RNEA with zero velocity; Coriolis is RNEA with zero acceleration and no gravity; forward dynamics solves M qdd = tau - C qd - g.
- **This numpy RNEA is our own physics code.** It is the independent reference used by the tests because Pinocchio has no Windows wheel. This is a deviation from plan section 3 ("no own physics code"); the MuJoCo check below is the second, independent engine.
- Units: SI in the base frame. Gravity is -9.81 m/s^2 along -z of the base frame.

**Step 3: MuJoCo adapter (done; mujoco installed)**
- Install: `uv pip install --python .venv312\Scripts\python.exe mujoco` gave mujoco 4.2.0 (Windows wheel) plus `mujoco-core`, `mujoco-studio`, `mujoco-studio-wasm`, `pyopengl`, `websockets`, `glfw`. Added `mujoco` to `requirements/py312-full.in` and regenerated `requirements/py312-full.lock.txt` with the same uv command. The lock diff only adds these packages.
- `urdf2dt/dynamics/mujoco_adapter.py`: MJCF generated from the chain (not MuJoCo's URDF compiler, so frames and inertia are the tree's own). Armature, damping, friction and limits are 0. Uses `mj_inverse`, `mj_fullM` and `qfrc_bias`.

**Step 4: validation (benchmark group)**
All in `pytest -m benchmark`. Measured values:
- Planar 2R against the closed form: mass matrix, gravity and inverse dynamics, tolerance 1e-10 N m. Measured worst error 3.6e-15 N m (over 25 states).
- Numpy RNEA against MuJoCo, UR5 (thesis inertias, mapped) and Panda, 20 random states: inverse dynamics, M and g, tolerance 1e-8. Measured worst error with the thesis values: UR5 2.8e-14 (inverse dynamics), 2.1e-14 (gravity), 2.2e-15 (M). Earlier with the stand-in sphere inertia: 2.1e-14, 2.1e-14, 3.1e-15. Panda 1.3e-15 (M), 3.6e-15 (g), 2.7e-15 (inverse dynamics), single-state check. These check the algorithms; the UR5 values are estimates (see above).
- M symmetric (1e-12 relative) and positive definite: UR5 and Panda, 20 states each.
- Mdot - 2C skew-symmetric: C built from Christoffel symbols of M (central differences, h = 1e-6), tolerance 1e-6 relative. C qd also equals the RNEA Coriolis term.
- Forward then inverse dynamics returns tau: 1e-9 N m, UR5 and Panda.
- Energy conservation, Panda, RK4, dt = 1e-3 s, 2 s, no torque, no friction: measured max relative drift **8.3e-7** (max |dE| 7.45e-5 J on E0 = 89.3 J). Test bound 1e-6.
- Published data: the UR5 masses in the model equal the UR table exactly (test `test_ur5_loads_published_masses`). No published torques were used.

**Step 5: API (done)**
- `Robot.mass_matrix(q)`, `Robot.gravity(q)`, `Robot.inverse_dynamics(q, qd, qdd)`, `Robot.forward_dynamics(q, qd, tau)`, `Robot.inertia_issues()`. Units SI and conventions in the docstrings.

**Open questions**
- UR5 tensors are cylinder estimates from the thesis, not measured. A measured or identified set would replace them; the mapping stays the same. Kovincic et al. (2019) and Raviola et al. (2021) could not be read: research.jku.at returned 403 and iris.polito.it returned 403 for the PDF. The thesis convention is confirmed by its eq. (3.8): the tensor is about the centre of mass Gi.
- The UR5 sample in the app now carries the thesis inertials (added on the owner's OK). Its dynamics are no longer zero; the tensors are cylinder estimates, see robots/ur5/README.md.
- The energy test now runs in about 16 s (earlier 5 min, before the phase 5 faster mass matrix); it passes.
- The Panda URDF's `panda_link8` has no inertial (treated as massless, warned).

## Phase 5 — step 1: faster dynamics (done)

- Mass matrix now comes from link Jacobians in a few numpy calls: M = sum_k m_k Jv_k' Jv_k + Jw_k' I_k Jw_k (the same matrix as CRBA; no RNEA column loop). `np.cross` in the RNEA recursion replaced by a 3-vector helper, and forward dynamics does one RNEA call (C qd + g) plus one mass matrix, sharing one forward-kinematics pass.
- Panda (`robots/panda/panda_serial.urdf`), same machine, mean of 50 calls: mass matrix 24.3 ms -> 0.8 ms; forward dynamics 31.2 ms -> 1.5 ms (target under 2 ms); gravity 3.7 -> 1.5 ms; inverse dynamics 3.5 -> 1.3 ms.
- Energy test (Panda, RK4, 2 s): about 5 min -> 14.3 s. Drift bound 1e-6 unchanged.
- Validation unchanged at the stated tolerances (MuJoCo 1e-8, closed-form planar 1e-10, skew-symmetry, forward-then-inverse 1e-9). New test: the Jacobian-form mass matrix equals the RNEA column reference at 1e-12.
- Full suite: 895 passed, 1 skipped, 4 xfailed (`.venv312`, all groups).

## Phase 5 — step 2: FastAPI service (done)

- Packages approved by the owner, added to `requirements/py312-full.in` and the lock (`uv pip compile`, same command as before): `fastapi` 0.168.3, `uvicorn` 0.58.0, `httpx` 0.29.0 (with starlette, pydantic 2.14.4 and their dependencies). The lock diff only adds lines; no existing version changed.
- `urdf2dt-api/urdf2dt_api/`: `app.py` (routes), `display.py` (decimal, degree/radian display), `recent.py` (existing-only recent items), `__main__.py` (`python -m urdf2dt_api`, bound to 127.0.0.1). Pytest finds it through `pythonpath` in `pyproject.toml`.
- Endpoints: health, samples, open (sample or path), robot info, tree, DH (precision), FK, Jacobian, IK, manipulability, workspace (capped cloud), dynamics, project save and open (SQLite, through `ProjectStore`), file check. Every response has a `units` entry. Errors use `{"error": {code, message}}`.
- Core additions: `urdf2dt/counts.py` (`link_count`, one count for every screen) and `Robot.coriolis(q, qd)`.
- Tests: `tests/test_api.py` (23 httpx tests through `httpx.ASGITransport`, every endpoint, values equal to the core called directly).
- Phase-0 bug tests (`tests/test_current_app_bugs.py`): the four strict xfails now call the rebuild's code (`urdf2dt_api.display.decimal`, `urdf2dt_api.display.angle_display`, `urdf2dt_api.recent.visible_recent`, `urdf2dt.counts.link_count`). The xfail marks are removed. They no longer test the legacy Qt modules, which keep their own behaviour.
- Note: the UR5 sample (`robots/ur5/ur5_serial.urdf`) has no `<inertial>`, so its mass matrix is zero and forward dynamics returns 422 `singular_mass_matrix`. The UI must show this state. Open question for the owner: which inertia source the 1.0 industrial-arm sample uses (the phase-3 stand-in is only in the test).
- Full suite (`.venv312`): 922 passed, 1 skipped, 0 xfailed.

## Phase 5 — step 2b: viewport data in the API (done)

- `POST /api/robots/{id}/frames` (chain link poses and DH frames), `GET /api/robots/{id}/visuals` (visual geometry per link from the URDF: STL meshes, boxes, cylinders, spheres; other mesh formats are reported as `unsupported`), `GET /api/robots/{id}/meshes/{n}` (STL, simplified above 20,000 triangles by vertex clustering, plan 4f.7).
- Simplification is a shortcut: vertex clustering keeps sharp edges poorly; it is for display only, never for measurement.
- Tests: `tests/test_api.py` (frames, visuals, mesh endpoint) and `tests/test_api_meshes.py` (STL round trip, ASCII, budget and bounds on an 80,000-triangle sphere).
- Not done: DAE and OBJ meshes (the UR5 sample has no meshes; the Panda sample uses STL).

## Phase 5 — step 3: web UI (done, with the gaps listed)

- `urdf2dt-web/`: Vite 6.3.5, TypeScript 5.8.3, three 0.170.0 (approved packages, pinned exact), Vitest 3.1.4 with jsdom 26.1.0. Screens: Start, Workspace (viewport with robot meshes and DH frames, joint sliders, DH table, chain summary), Structure (read only), Kinematics (FK pose, Jacobian, IK target with solutions), Dynamics (gravity, Coriolis, mass matrix, inverse and forward dynamics), Analysis (manipulability and a workspace sample, top view), Settings. Menu groups Model, Simulate, Verify, Share; Simulate and Share entries show "after 1.0" and do not link.
- Must-haves from plan 4c: precision (default 4) and degree/radian toggle; a unit on every value; one link count from the API (`urdf2dt.counts.link_count`); designed empty, loading, error and warning states; undo and redo of joint poses; autosave with crash recovery (banner on next start); command palette (Ctrl K) and shortcuts (Ctrl Z, Ctrl Shift Z, Alt 1 to 7); light theme; layout from 1024 px.
- Tests: 56 Vitest tests (format, settings, history, session, autosave and recovery, recent list, routes, commands, palette, API client with mock fetch, Start screen and Dynamics warning in jsdom). `npm run typecheck` clean, `npm run build` clean.
- Gaps (not done in this step): undo and redo cover joint poses only, not settings or other edits; the workspace cloud is drawn as a 2D top view, not in the 3D viewport; the DAE and OBJ meshes are not drawn; no keyboard focus trap in the palette beyond Escape; the Kinematics IK target fields show raw numbers, not the chosen precision; the bundle is 544 kB (three.js), no code splitting yet.
- Phase-0 bug tests (`tests/test_current_app_bugs.py`) now pass against the rebuild (see step 2 above). The Vitest tests repeat the same cases for the web UI.

## Phase 5 — step 4: run it (done)

- `python scripts/dev.py` starts the API (127.0.0.1:8765) and the Vite dev server (127.0.0.1:5173). Checked here: both answered; stopped afterwards.
- `python scripts/capture_screens.py` drives headless Edge through the DevTools protocol and saves `docs/design/screens/01-start.png` ... `11-workspace-panda-meshes.png` (1440 x 900; light theme and 1024 px variants included). Screens 01 to 11: Start, Workspace (UR5), Kinematics, Dynamics, Analysis, Structure, Settings, command palette, light theme with degrees, 1024 px, and the Panda with meshes.
- The UR5 sample has no meshes, so its Workspace shows frames and links only. The Panda, opened by path, shows its STL meshes.

## Phase 5 — step 5: Tauri shell (blocked: Rust not installed)

- Blocked on the Rust install. `rustup-init` was refused by the permission system (auto mode), so the install was not retried. No Rust or Cargo on this computer; nothing compiled.
- Written: `urdf2dt-desktop/src-tauri/` (Cargo.toml, build.rs, lib.rs and main.rs, tauri.conf.json, capabilities/default.json), `urdf2dt-desktop/sidecar/urdf2dt_api.spec` (PyInstaller, not run: PyInstaller is not installed), and `urdf2dt-desktop/BUILD.md` with the steps and open questions.
- The API serves the built web UI at `/` when started with `--web-dist`, and reads sample files from `URDF2DT_ROOT`. The Tauri shell relies on both (tested: `tests/test_api.py::test_web_ui_is_served_at_root_when_built`).
- Missing before a build: icons (`icons/icon.png`), the Rust toolchain, PyInstaller (a lock change, needs owner approval).

## Phase 5 — summary

- Steps done: 1 (dynamics speed), 2 (API), 3 (web UI), 4 (run and screenshots). Step 5 blocked as above.
- Full suite: 934 passed, 1 skipped (Pinocchio), 0 xfail; Vitest 56 passed; `tsc` clean; `vite build` clean; API `mypy` clean.
- Phase 5 is planned for review by a stronger model (plan 4f.5); this step was built by Haiku at the owner's request.

## Phase 5 — review fixes (from the planning session)

Commits on `preserve/app-build-2026-11-15`, one topic each: viewport and F shortcut (cef2125), header and status bar (e6b9949), undo and IK precision (0545aa1), per-point manipulability in the API (57b3661), workspace cloud in 3D (43d327c), a test fix (171a60d), OBJ and DAE in the API (41d3c14), OBJ and DAE in the viewer (3542552), code splitting (bb67b22), screenshots (a2857ca). No Rust install was attempted.

- Viewport: the robot is under a group rotated -90° about x, so URDF z is up and the floor grid is the URDF x-y plane. The camera frames the robot on load, on the "Fit view (F)" button and on F. Checked by eye for the Panda, UR5, SCARA and the scratch DAE and OBJ robots.
- Header: one row, with Model, Simulate, Verify and Share as dropdowns; the pages of the current group form a tab bar under it. Items after 1.0 stay greyed in the dropdowns. The status bar sits at the bottom of the window (flex column; the screen area takes the rest and scrolls).
- IK target fields show the chosen decimal places. The full value is kept and used unless the text was edited.
- Undo and redo cover joint poses, the IK target and settings (theme, angles, decimals). Settings changes made while a robot is open are undoable; before a robot opens they are only stored. Undo restores the theme and the stored settings.
- Workspace cloud: 3D by default (points coloured by manipulability, with a legend); the 2D top view is an option with the same colour scale. The API returns one manipulability value per returned point.
- DAE and OBJ meshes: the API serves the file bytes with the format on each mesh entry; the viewer parses them with three's `ColladaLoader` and `OBJLoader`. Their meshes are simplified in the browser with the same vertex-clustering budget (20,000 triangles) as the STL path. Their own colours are not used. Checked in the browser on two scratch robots (a DAE upper arm and forearm from the UR5 meshes, and a cube OBJ); no DAE or OBJ robot is in the screenshot set.
- Code splitting: the 3D viewer and the mesh loaders load on demand. Main chunk 46.6 kB (was 578 kB); three.js is a separate 580 kB chunk (148 kB gzip). The start page and the other screens do not load three.js.
- Screenshots: the review-era set is in `docs/design/screens/before/`; the new set is in `docs/design/screens/` (01 to 12, with 05b for the 2D cloud and 12 for the SCARA). The capture script takes the new screens too.
- Tests after these fixes: Python 935 passed, 1 skipped (Pinocchio), 0 failed; Vitest 64 passed (13 files); `tsc` clean; `vite build` clean; API `mypy` clean; legacy `urdf2dt.ui` import OK.
- Open: the Open dialog does not ask for a tip link. A URDF with several leaves (for example `robots/ur5/ur5_upstream.urdf`) is refused with 422 "Choose tip=". The API accepts the choice; the UI does not offer it yet. The Settings form is not refreshed when undo changes a setting while the screen is open. DAE and OBJ colours are not used.

## Phase 6 — reports, packaging and release (1.0 scope)

Built by Haiku, one topic per commit, on `preserve/app-build-2026-11-15`. Not pushed, not tagged, nothing published.

**Step 1: UI fixes from the phase 5 review (done)**
- Floor grid: a `GridHelper` lies in its local x-z plane; placed in the robot group unturned it stood as a wall. The grid is turned on its own (`viewport/grid.ts`), used by the robot viewer and the cloud. Checked in the workspace and analysis screenshots.
- Tip choice: the core raises `TipChoiceError` (a `ValueError`, message unchanged) with the sorted leaves; the API's 422 carries `leaves`. The Start screen shows a tip picker (`tool0` by default) and reopens the file with the choice. Tests: `tests/test_api.py` (upstream UR5 refuses, then opens with `tool0`); Vitest (`views.test.ts`).
- Settings follow undo: the Settings screen subscribes to the session and refreshes precision, angle unit and theme. Test: set, undo, the field shows the old value.
- Condition number: `formatCondition` shows "≥ 1e12 (singular)" for a singular Jacobian above 1e12, "∞" for an infinite value. Tests in `format.test.ts`.
- Screenshots retaken into `docs/design/screens/` (01 to 14; 13 is the Reports screen, 14 the tip picker).

**Step 2: reproducible reports (done)**
- `urdf2dt/reports/`: `content.py` (`build_content`: inputs, versions, results, validation; one digest), `html.py`, `pdf.py` (matplotlib text pages, no creation date, so the same content gives the same bytes), `storage.py` (`save_report` into a `ProjectStore`; the robot and its source model are reused).
- PDF library: matplotlib, already in the lock. Declared as a core dependency in `pyproject.toml` (no lock change: the lock already had it through the `research` extra). No new package was needed.
- API: `POST /api/robots/{id}/reports` (format html or pdf, q, precision, angle unit, project file). Returns the bytes as base64, the report id, the digest and the file name. 422 for an unknown format, a missing folder or a file that is not a project.
- Reports screen under Share (the "phase 6" placeholder is gone). Shows where the report is stored, its digest, a download and a sandboxed HTML preview.
- Tests: `tests/test_reports.py` (8): same inputs give identical content, digest and PDF bytes; only the generation time differs between runs (HTML); a changed input changes the digest; the UR5 sample's validation says "not passed" (no inertia); degrees and precision; storage round trip. `tests/test_api.py` (report endpoint).
- Known layout limit: a wide table (7 joints or more with long names) shrinks the PDF body text (6.9 pt for the UR5). Checked by rendering the Panda report pages to PNG.

**Step 3: packaging for Windows (done for Windows x64; macOS and Linux not built)**
- Done: `urdf2dt-desktop/portable/launcher.py` (starts the API on 127.0.0.1, a free port if 8765 is busy; serves the built web UI; opens the browser; `--no-browser` for tests). `urdf2dt_portable.spec` (folder build; web UI and the UR5 sample as data; matplotlib kept). `build_portable.py` (npm build, PyInstaller, zip `dist/URDF2DT-<version>-<platform>.zip`, `dist/SHA256SUMS`).
- Tests: `tests/test_portable.py` (3): zip and checksum round trip; platform tag; the launcher answers `/api/health` and serves the UI from source.
- Install: PyInstaller 6.22.3 into `.venv312` (approved in chat; the first attempt had been refused by the permission check). Lock commit `8d314e4`: `pyinstaller` added to `requirements/py312-full.in`; the lock gains pyinstaller, pyinstaller-hooks-contrib, altgraph, pefile, pywin32-ctypes, setuptools and macholib (darwin only). No existing pin changed. The lock was merged by hand, not regenerated with `uv pip compile`; a regeneration check is still open.
- Build fix: commit `f2c844a` (the spec's repository root was two levels too high on the first run).
- Build: `.venv312\Scripts\python.exe urdf2dt-desktop\portable\build_portable.py` (web build, PyInstaller folder, zip, `SHA256SUMS`). Output in `dist/` (ignored by git, not committed):
  - `dist/URDF2DT-1.0.0-dev-windows-x64.zip`: 83,972,102 bytes; SHA-256 `3c6bc8c32905a03f372f36beb14aef49bbd766c5e20d8881b9e4937a88fc1ef9`
  - `dist/SHA256SUMS`: 100 bytes, one line for the zip
  - `dist/URDF2DT/` folder: `URDF2DT.exe` 22,652,011 bytes; folder total 184,341,336 bytes uncompressed.
- Smoke test (the zip extracted to a scratch folder, not the build folder; `URDF2DT.exe --no-browser`):
  - `GET /api/health`: `{"status":"ok","version":"1.0.0-dev","open_robots":0}`; `GET /` returns 200 (the built UI); `GET /api/samples` lists `ur5`.
  - `POST /api/robots` with `{"sample":"ur5"}`: id `r1`, base `world`, tip `tool0`, 6 DOF.
  - `POST /api/robots/r1/fk` at q = 0: position [0.81725, 0.19145, -0.00549] m; at q = [0.5, -1.0, 1.2, 0, 0.3, 0]: position [0.45328, 0.46160, 0.27126] m.
  - The process was stopped by PID; port 8765 stopped answering.
  - Not checked in the browser this time (the UI's 200 response only).
- The build uses `APP_VERSION` `1.0.0-dev`; the zip name will carry this until the tag is cut.
- Tauri files stay as they were (not built; Rust not installed).

**Step 4: release docs (done)**
- `README.md` rewritten for 1.0: install from source, run, UR5 sample, tip choice, Python API (the snippet was run in the fresh clone), screenshots, limits.
- `CHANGELOG.md`: 1.0.0 entry and the upgrade note for 0.4 projects (`import_legacy_project`, checked against the code).
- `THIRD_PARTY_NOTICES.md`: engines and packages with versions from the lock and licences from package metadata. The Panda model's licence is not stated in its files: flagged.
- `urdf2dt-desktop/BUILD.md`: the portable Windows steps (with the PyInstaller status), the macOS and Linux steps marked untested, the Tauri steps kept.

**Step 5: acceptance (fresh clone)**
- Clone: `git clone` of this repo into the session scratchpad (`clone/`), on `preserve/app-build-2026-11-15` at `6cd232a`, then README fixes.
- Steps as written in the README, Windows PowerShell (times wall-clock):
  - `py -3.12 -m venv`: **failed**: "No suitable Python runtime found". Python 3.12 is not registered with the `py` launcher on this computer (only uv's copy). The clone used uv's Python 3.12 path. README now says how to check (`py -0p`) and what to install.
  - `pip install -r requirements\py312-full.lock.txt`: 09:49 min (07:29:05 to 07:38:53), empty pip cache. The lock holds Qt, VTK and Jupyter, which is most of it. **Over the ten-minute target.** Not fixed: a lighter 1.0 environment is needed (open item).
  - `pip install --no-deps -e .`: 23 s. `npm ci`: 33 s. `npm run build`: 8 s.
  - Run: `launcher.py`: the API answered `/api/health` (status ok), `/` served the built UI (HTML), the UR5 sample opened (200), the upstream UR5 asked for a tip with its leaves (422, `tool0` among them). The built UI loaded in the browser pane (start screen).
  - The README's Python snippet ran in the clone: FK, Jacobian shape, manipulability, DH row, gravity, one report stored in SQLite.
  - Issues fixed in the README: the Python 3.12 note and the measured install time (the README had a placeholder for the time until this run). No other step broke.
- Full Python suite in the fresh clone (`pytest -q`, all markers): **948 passed, 1 skipped** (2 min 21 s). Main repo, not-benchmark group: 890 passed (the 58 benchmark tests are in the full run). Before phase 6 the same split was 877 + 58.
- Vitest: **70 passed** (13 files, was 64). `tsc --noEmit` clean. Project `mypy` clean (106 files).

**Open before a 1.0 tag**
- Confirm the lock with a `uv pip compile` run (the lock was merged by hand for PyInstaller).
- Windows exe not yet checked by a second person or machine; the exe has no code signature.
- Lighter install path for the 1.0 app (the lock is about 11 minutes with pip).
- Panda model licence check (THIRD_PARTY_NOTICES.md).
- macOS and Linux: CI runs and a real run of the portable build; the notarisation and code signing for macOS and Windows are release work.
- Rust and Tauri: not installed (owner approval still needed; not attempted).
- Version string stays `1.0.0-dev` until the tag.
- UR5 sample had no inertia data (dynamics were zero). Resolved in phase 3 follow-up: the sample now carries the thesis inertials (estimates, not measured).

## 1.0.0 (22 December 2026)

- Desktop only: the browser mode, the local server and the API page are gone. The screens talk to the engine inside the process.
- New: linked joints, xacro, repairs, mass estimates, collision and limit checks, tool dragging, motion and planning,
  simulation, balance, vehicle models, projects with notes, import of 0.4 projects, exports.
- Bugs found by looking and by testing on clean computers: Z-up `.dae` parts were drawn tipped over; mesh `scale` was ignored;
  the UR5 took its shapes from another robot's folder; an application-wide event filter crashed the window on Linux.
- All robots (`scripts/check_all_robots.py`): 303 of 315 files pass every feature. The other 12 have no moving joint (8),
  no robot in them (2), a link with two parents (1) or an undefined xacro macro (1).
- Pinocchio: 294 of 294 robots agree (`docs/pinocchio_comparison.md`).
- Setup files are built, installed and self-tested by `.github/workflows/release.yml`. The download page is `site/`,
  published from the `gh-pages` branch.
- Not done: code signing (a yearly cost, needs the owner's identity), a Mac version for Intel chips (no MuJoCo build).

## 1.1.0

- Obstacles, exact collision shapes (`convex_parts.py`), smooth and straight motions, payload, compare, edit robot, tour,
  update check, ROS 2 trajectory file, new manual (`scripts/build_manual.py`). What each does is in `CHANGELOG.md`.
- Not done: a live ROS 2 connection. It would drive real motors and could not be tested here.
