# URDF2DT

URDF2DT reads a robot description (URDF) and gives you the numbers an engineer needs for a
serial robot arm: the standard Denavit–Hartenberg (DH) table, forward and inverse kinematics,
the Jacobian and singularity measures, the workspace and the dynamics. It also checks collisions,
plans and plays motions, and simulates the arm. It is a desktop app and works offline. Every result shows its unit and the precision you chose, and every
report records the inputs, versions and results it was made from.

![The workspace screen with the UR5 sample](docs/design/screens/02-workspace.png)

## Download

**[Download URDF2DT for Windows, macOS or Linux](https://abdelrahman-288.github.io/URDF2DT/)**

The setup files are not code-signed, so Windows and macOS warn the first time; the page shows what to click.
See [CHANGELOG.md](CHANGELOG.md) for what is in this version.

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

The app opens in its own window. It starts no server and opens no network port. Close the window to stop it.

## First steps

1. On **Start**, choose **Open the sample arm** (a Universal Robots UR5), or **Browse** for your own `.urdf` or
   `.xacro` file. A file with small faults is not refused: the app lists the repairs it would make and asks.
2. **Model › Workspace**: drag the joint sliders, or press **Move tool** and drag the tool in the 3D view.
   The checks panel warns about joint limits, singular poses, and parts that touch each other or the floor.
   Add a table, walls or boxes under **Around the robot**. A robot with several ends has a **Tip link** menu.
3. **Model › Kinematics**: inverse kinematics to a position and an orientation.
4. **Model › Dynamics**: gravity, mass matrix, inverse and forward dynamics. If the file has no masses, the app
   can estimate them from the shapes; every result then says "estimated". **Payload** compares the torque of each
   motor with its limit. **Model › Edit robot** tries other lengths, limits and masses.
5. **Simulate › Motion**: save poses in the Workspace, then plan, play and plot the motion between them.
   **Simulate › Simulation** lets the arm fall, or hold a pose. **Simulate › Vehicles** has simple drone,
   underwater, wheeled and legged models (experimental).
6. **Verify › Analysis**: manipulability and the reachable workspace. **Verify › Compare**: two robots side by side.
7. **Share**: reports (HTML, PDF), projects with review notes, projects from the old 0.4 app, and export to CSV,
   MATLAB, Python, MuJoCo and URDF.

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

## Projects from version 0.4 (Qt)

Projects saved by the 0.4 (Qt) application are folders with `project.json`, or ZIP files of such
folders. Open **Share › Projects › Import** and choose one. The old files are not changed.

## Tests

```powershell
.\.venv312\Scripts\python.exe -m pytest -q -m "not benchmark"      # the fast suite
.\.venv312\Scripts\python.exe -m pytest -q -m benchmark -s         # timings and the long checks
cd urdf2dt-web; npm test; cd ..                                     # the screens
```

## Documents

- [User manual (PDF)](User%20Manual/URDF2DT_User_Manual.pdf), written in [docs/manual/manual.md](docs/manual/manual.md).
- [CHANGELOG.md](CHANGELOG.md): what changed in each version, and the upgrade note for 0.4 projects.
- [urdf2dt-desktop/BUILD.md](urdf2dt-desktop/BUILD.md): building the app and the setup files.
- [docs/pinocchio_comparison.md](docs/pinocchio_comparison.md): every robot compared with Pinocchio.
- [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md): the licences of the engines and packages we ship.
- [docs/PROGRESS.md](docs/PROGRESS.md): the build log, with test counts.
- [LICENSE](LICENSE): this project's licence.

## Limits

- The DH model, inverse kinematics and dynamics are for one arm at a time: from the base to the chosen tip.
- Collision checks use a few convex pieces for each part, so a touch can be reported slightly too early.
- Payload and comparison use the masses and torque limits in the file, for an arm that stands still.
- The simulation has joint limits but no contact with the floor or between links.
- Vehicle models are textbook models, not compared with real vehicles.
- The setup files are not code-signed, and there is none for Macs with an Intel chip.
- The UR5 sample's inertias come from its public description, not from measurements.
