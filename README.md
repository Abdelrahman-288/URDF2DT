# URDF2DT

URDF2DT reads a robot description (URDF) and gives you the numbers an engineer needs for a
serial robot arm: the standard Denavit–Hartenberg (DH) table, forward and inverse kinematics,
the Jacobian and singularity measures, the workspace, and the dynamics at a pose. It runs on
your computer, offline. Every result shows its unit and the precision you chose, and every
report records the inputs, versions and results it was made from.

![The workspace screen with the UR5 sample](docs/design/screens/02-workspace.png)

**Version 1.0 covers robot arms** (serial chains, including trees with a serial arm inside).
Mobile robots, drones, simulation and collision are on the roadmap, not in this release. See
[CHANGELOG.md](CHANGELOG.md) for what is in 1.0 and [docs/REBUILD_PLAN.md](docs/REBUILD_PLAN.md) for the plan.

## Install from source

You need Python 3.12, Node.js 20 or later, and git. Run `py -0p` on Windows to see the Python
versions the launcher knows; if 3.12 is not in the list, install it from python.org first (or
`uv python install 3.12`) and use its `python.exe` path in place of `py -3.12`.

The package install took about **11 minutes** in a fresh clone on the development computer (Windows 11,
empty pip cache). The web build takes about 40 seconds. Times on your computer will differ.

**Windows (PowerShell):**

```powershell
git clone https://github.com/Abdelrahman-288/URDF2DT.git
cd URDF2DT
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements\py312-full.lock.txt
.\.venv312\Scripts\python.exe -m pip install --no-deps -e .
cd urdf2dt-web
npm ci
npm run build
cd ..
```

**macOS and Linux (bash):**

```bash
git clone https://github.com/Abdelrahman-288/URDF2DT.git
cd URDF2DT
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements/py312-full.lock.txt
.venv312/bin/python -m pip install --no-deps -e .
(cd urdf2dt-web && npm ci && npm run build)
```

macOS and Linux are not tested for 1.0 yet; see [BUILD.md](urdf2dt-desktop/BUILD.md).

The lock file pins every package the tests and the app use. It is large because it also holds
the research and notebook tools (Qt, VTK, Jupyter), and that is most of the install time. A lighter
environment is not yet made for 1.0.

## Run the app

Windows:

```powershell
.\.venv312\Scripts\python.exe urdf2dt-desktop\portable\launcher.py
```

macOS and Linux:

```bash
.venv312/bin/python urdf2dt-desktop/portable/launcher.py
```

The launcher starts the local API on `127.0.0.1:8765` (another free port if that one is busy),
serves the web interface that you built above, and shows it in the URDF2DT desktop window (Qt).
Close the window to stop the app; `--browser` opens your web browser instead. Nothing leaves your computer.

## Open the UR5 sample

1. On **Start**, choose **Open the sample arm**. The Universal Robots UR5 is loaded with its
   six joints.
2. **Model › Workspace** shows the robot, its DH frames and the joint sliders. Drag a slider or
   press **Random pose**; **Undo** and **Redo** (Ctrl+Z and Ctrl+Shift+Z) go back and forward.
3. **Model › Kinematics** gives the tool pose, the Jacobian and inverse kinematics to a target.
4. **Model › Dynamics** computes gravity, the mass matrix and the inverse and forward dynamics.
   The sample file has no inertia data, so its mass matrix is zero and forward dynamics says so.
5. **Verify › Analysis** shows manipulability at the pose and a sampled workspace.
6. **Share › Reports** writes an HTML or PDF report of the pose into a SQLite project file.

To open a robot with several ends (for example `robots/ur5/ur5_upstream.urdf`), type its path
on **Start**. The app then lists the ends and asks which one is the tip; `tool0` is the usual
choice for the UR5.

![Choosing the tip of a URDF with several ends](docs/design/screens/14-open-tip-choice.png)

**Settings** (top right) sets the decimal places, degrees or radians, and the light or dark theme.

## Use the Python API

The package `urdf2dt` is installed by the steps above. Import it and open a robot:

```python
from urdf2dt import open_robot

robot = open_robot("robots/ur5/ur5_serial.urdf")   # a file path; tip= picks the end if there are several
q = [0.0, -1.5708, 1.5708, 0.0, 0.0, 0.0]          # joint values in rad (m for a prismatic joint)

tool = robot.fk(q)                 # 4x4 pose of the tool in the base frame (metres)
print(tool[:3, 3])                 # tool position, m
print(robot.jacobian(q).shape)     # (6, 6): linear rows then angular rows
m = robot.manipulability(q)
print(m.yoshikawa, m.condition_number, m.singular)
print(robot.dh_table()[0])         # one standard DH row
print(robot.gravity(q))            # N m, needs inertia in the URDF
```

Reports from Python use the same numbers as the app:

```python
from urdf2dt.reports import build_content, render_html, render_pdf, save_report
from urdf2dt.storage.store import ProjectStore

content = build_content(robot, q, precision=4, angle_unit="rad")
html = render_html(content, generated_at="2026-12-20T10:00:00Z").encode("utf-8")
pdf = render_pdf(content, generated_at="2026-12-20T10:00:00Z")
with ProjectStore("my_reports.sqlite") as store:
    report_id = save_report(store, robot, "pdf", pdf)
```

The API for the web interface is FastAPI; its endpoints are in `urdf2dt-api/urdf2dt_api/app.py`.

## Projects from version 0.4 (Qt)

Projects saved by the 0.4 (Qt) application are folders with `project.json`, or ZIP files of such
folders. Read them into a SQLite project with `urdf2dt.storage.legacy.import_legacy_project`
(see the upgrade note in [CHANGELOG.md](CHANGELOG.md)). The old files are not changed.

## Tests

```powershell
.\.venv312\Scripts\python.exe -m pytest -q -m "not benchmark"      # the fast suite
.\.venv312\Scripts\python.exe -m pytest -q -m benchmark -s         # timings and the long checks
cd urdf2dt-web; npm test; cd ..                                     # the web interface
```

## Documents

- [CHANGELOG.md](CHANGELOG.md): what changed in 1.0.0, and the upgrade note for 0.4 projects.
- [urdf2dt-desktop/BUILD.md](urdf2dt-desktop/BUILD.md): building the Windows portable app, and the
  untested macOS and Linux steps.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): the licences of the engines and packages we ship.
- [docs/PROGRESS.md](docs/PROGRESS.md): the build log, with test counts.
- [LICENSE](LICENSE): this project's licence.

## Limits of 1.0

- Robot arms only. Trees are reduced to their serial chain for the DH model.
- No simulation, collision or mission screens yet (the menu shows them as "after 1.0").
- Windows is the tested platform. macOS and Linux steps are written but not run.
- The app is not code-signed, and there are no installers beyond the portable zip.
- The UR5 sample file has no inertia data; use a robot with `<inertial>` data for dynamics.
