# Changelog


## Unreleased: fixes from testing every robot

- Robots with fingers, sensors or several arms open at once, at the end of the arm (tool0,
  flange, end effector); a Tip link menu in the Workspace switches to another end.
- Joint sliders follow the mouse smoothly; one drag is one Undo step.
- IK Solve was blocked by the browser when the target had more than two decimals; fixed.
- Axes a rounding residue from parallel (Kinova, Schunk LWA4P, AL5D, PhantomX) open with a
  warning instead of being refused. 283 of the 310 files under robots/ now pass every feature
  (scripts/check_all_robots.py); the other 27 are grippers with coupled joints, mobile bases with
  no moving joint, or broken files, and say why.
- Forward dynamics on a file without mass data names the links that lack it and keeps the other
  results.
- After an update the window never shows the old screens from its cache.

## 1.0.0 (not yet tagged)

The first release of the rebuilt URDF2DT, for robot arms. The rebuild replaces the 0.4 Qt
application with a Python core, a local API and a web interface. Versions before 1.0 are not
listed here; the build log is in `docs/PROGRESS.md`.

### Added

- **Robot model and import.** URDF files with branches, fixed and mimic joints and several roots.
  The serial chain of a tree gives the DH model. Unsupported parts load with a warning, not a rejection.
- **Python API** (`urdf2dt.open_robot`): DH table, forward kinematics (DH and URDF), Jacobian,
  manipulability and singularity, inverse kinematics with joint limits, workspace sampling (100,000
  poses in about 1.5 s for the UR5 on the development computer), and dynamics: inertia checks,
  gravity, Coriolis, mass matrix, inverse and forward dynamics.
- **Validation.** Dynamics are checked against MuJoCo, against a closed-form two-link arm, for
  energy conservation and for skew-symmetry of the Coriolis form. Forward kinematics are checked
  against central differences and against the URDF joint origins.
- **Reports** (HTML and PDF). A report records the URDF content hash, robot name, joint values,
  settings, app version, git commit, Python and numpy versions, and the results (DH table, forward
  kinematics, Jacobian, manipulability, gravity and mass matrix at the pose, validation status), with
  units and the chosen precision. The same inputs give the same content; only the generation time differs.
  Each report is stored in a SQLite project file. API: `POST /api/robots/{id}/reports`.
- **SQLite projects.** Robots, models, sessions, validation runs and reports in one file, with
  migrations and a round-trip test for the old project formats.
- **Web interface.** Start (open the UR5 sample, a URDF file by path, recent items that still exist),
  Workspace (3D view with the robot and DH frames, joint sliders, undo and redo), Structure,
  Kinematics, Dynamics, Analysis (manipulability and workspace cloud in 3D or top view), Reports,
  Settings (decimal places, degrees or radians, theme), a command palette (Ctrl K) and keyboard shortcuts.
  Auto-save with recovery after a crash.
- **Tip choice.** A URDF with several ends asks which one is the tip (for example `robots/ur5/ur5_upstream.urdf`).
- **Portable Windows app** (`urdf2dt-desktop/portable/`): a desktop window (Qt WebEngine) over the local
  API, with a loading screen, the app icon, a Browse button with the Open dialog, and Save dialogs for
  reports. Built with PyInstaller 6.22.3 (locked). The build script writes a zip and `SHA256SUMS`.
  See `urdf2dt-desktop/BUILD.md`.

### Changed

- The number display follows one rule everywhere: the chosen decimal places, a unit on every value,
  exponent form from 1e7, and "≥ 1e12 (singular)" instead of a raw condition number for a singular Jacobian.
- The floor grid lies under the robot in the workspace and analysis views.
- Undo and redo cover joint values, the IK target and the settings.

### Known limits in 1.0

- Robot arms only. Mobile robots, drones, underwater and legged robots, missions, simulation with
  collision, and the team and web features are not in 1.0.
- Windows is the tested platform. macOS and Linux steps are written in `urdf2dt-desktop/BUILD.md`
  but have not been run.
- The desktop shell (Tauri) is not built; it waits for the Rust toolchain.
- Installers and code signing are not done. The portable zip is unsigned.
- The UR5 sample's inertias are cylinder-model estimates from thesis tables, not measurements. Use measured
  inertial data for real dynamics.

### Upgrade note: projects from 0.4 (Qt)

The 0.4 application saved projects as folders with `project.json`, or as ZIP files of such folders.
1.0 keeps projects in SQLite. The import reads the old project and leaves the old files as they are:

```python
from urdf2dt.storage.store import ProjectStore
from urdf2dt.storage.legacy import import_legacy_project

with ProjectStore("my_projects.sqlite") as store:
    session = import_legacy_project(store, "path/to/old_project")   # a folder or a .zip
```

The import stores the original URDF and the presentation URDF as two model versions, the project
data as the session, and the other files of the project as session files. An invalid project raises
`ValueError` before anything is written. The 1.0 web interface does not yet list imported sessions;
open the URDF with `urdf2dt.open_robot` (use `tip=` when it has several ends). To return a session to
the old format, use `export_legacy_project`.
