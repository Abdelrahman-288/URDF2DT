# Changelog


## 1.0.0 (22 December 2026)

The first release of the rebuilt URDF2DT.

### A real desktop app

- The app runs in its own window with no local server and no network port. The browser mode and the API page are gone.
- Setup files for Windows (Start menu, `.urdf` double-click, uninstaller), macOS and Linux, each installed and tested
  on a clean computer by GitHub. They are not code-signed.

### New

- Drag the tool in the 3D view; the joints follow. Inverse kinematics takes an orientation as well as a position.
- Checks at every pose: joint limits, singular poses, parts near each other or the floor.
- Motion between saved poses with plots, playback, torque, collision check and a way round collisions.
- Simulation over time (falling or holding a pose), and a balance check for a standing robot.
- Vehicles (experimental): drone, underwater, wheeled and legged textbook models.
- Projects with review notes; projects from the 0.4 app can be imported; export to CSV, MATLAB, Python, MuJoCo, URDF.
- Linked (mimic) joints move together and count as one, so two-finger grippers now open.
- `.xacro` files open directly. Faulty files get a list of repairs to accept instead of a refusal.
- Masses can be estimated from the shapes when the file has none; the results are marked "estimated".
- Mesh `scale` is used: 54 robot files drew their parts at the wrong size before. Z-up `.dae` parts are no longer
  drawn tipped over by 90°.
- Every robot under `robots/` compared with Pinocchio: [docs/pinocchio_comparison.md](docs/pinocchio_comparison.md).

### Fixed while testing every robot

- Robots with fingers, sensors or several arms open at once, at the end of the arm (tool0,
  flange, end effector); a Tip link menu in the Workspace switches to another end.
- Joint sliders follow the mouse smoothly; one drag is one Undo step.
- IK Solve was blocked by the browser when the target had more than two decimals; fixed.
- Axes a rounding residue from parallel (Kinova, Schunk LWA4P, AL5D, PhantomX) open with a
  warning instead of being refused. scripts/check_all_robots.py runs every feature on the 315 files
  under robots/; the 12 that do not open have no moving joint, no robot in them, or a missing part.
- Forward dynamics on a file without mass data names the links that lack it and keeps the other
  results.
- After an update the window never shows the old screens from its cache.

### The rebuild

The rebuild replaces the 0.4 Qt
application with a Python core and new screens. Versions before 1.0 are not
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

### Changed

- The number display follows one rule everywhere: the chosen decimal places, a unit on every value,
  exponent form from 1e7, and "≥ 1e12 (singular)" instead of a raw condition number for a singular Jacobian.
- The floor grid lies under the robot in the workspace and analysis views.
- Undo and redo cover joint values, the IK target and the settings.

The limits of 1.0 are listed in [README.md](README.md#limits-of-10).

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
