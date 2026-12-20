# URDF2DT Rebuild Plan

Status: decisions settled 15 Dec 2026; ready to start phase 0. Nothing here has been implemented.

## 1. Goal

Grow URDF2DT from a Standard-DH frame editor into a cross-platform robot analysis and simulation tool:

- Kinematics: DH model building and validation, forward kinematics, Jacobians, inverse kinematics.
- Dynamics: inertia, gravity, joint torques, inverse and forward dynamics.
- Simulation: time-stepped motion with contacts, playback, and recording.
- Collision: pairwise and scene collision checks, with clearance distances.
- Analysis and reporting: singularity, manipulability, workspace, reproducible reports.
- Vehicle types: robot arms, drones (air: wind, gusts, rotor thrust), underwater ROVs and AUVs (water: density, current, buoyancy, added mass and drag, tether for ROVs), wheeled and legged robots, and arms mounted on vehicles.
- Accounts: sign in and sign up, team roles, and a team database that syncs with the local project library.

## 2. Decisions

| Decision | Choice | Reason |
| --- | --- | --- |
| Scope | Full analysis and simulation tool | Confirmed by owner. |
| Platforms | Windows, macOS, Linux | Confirmed by owner. |
| UI | Web front end (browser) in a local Python server; Tauri desktop shell for offline use | One UI runs on every OS; the same code can be hosted online later. Qt would also run cross-platform but needs a separate packaging path per OS. |
| Core language | Python 3.12 | Matches the existing validated kernel and tests. |
| Robot model | A general kinematic tree (serial chains, branches, several robots in one scene); DH is one view of a serial chain inside it | Legged robots, two-arm robots and arms on vehicles are trees. The current `SerialURDFParser` only accepts one chain. |
| DH conventions | Standard DH, Modified DH (Craig) and product of exponentials, with conversion between them | Textbooks and robot makers use all three. |
| Physics | Use existing engines, do not write new ones | Pinocchio (kinematics, dynamics, IK), MuJoCo (simulation, contacts), hpp-fcl or FCL (collision). |
| Storage | SQLite with migrations locally; URDF and portable ZIP stay as import and export formats | Single-file database, works offline. |
| Accounts and team data | Auth service plus PostgreSQL team database; local SQLite syncs to it | Sign-in needs a server; local-first keeps offline use. Passwords hashed (for example Argon2), never stored in plain text. |
| Team sync | Local first. Models are stored as immutable versions with a hash, so two offline edits become two versions, never a silent overwrite; the user merges or picks one in Review. The team database is self-hosted by the lab or hosted by the project (cost and host still to decide). | Offline work must never lose data. |
| User code | Plugins and scripts run in a separate process with no network, read-only access to the project they were started from, and a time and memory budget | Controller plugins and scripts are code other people write. |
| Air and water physics | MuJoCo plus added modules: rotor thrust and wind for drones; Fossen-style hydrodynamics (added mass, drag, buoyancy, current) for ROV and AUV | MuJoCo has basic fluid drag and wind settings, but not a full marine model (currents, tether, Fossen-style added mass) or rotor aerodynamics; these are extra modules that need their own validation. |

### Settled before building (15 Dec 2026)

| Question | Answer |
| --- | --- |
| Look of the app | Night Blue, as in the mockup screens (dark blue-grey, blue accent, Inter and JetBrains Mono) |
| Team database in 1.0 | None. 1.0 is fully offline with local SQLite; sign-in, sync, emails and the team server come in a later release. Their screens stay in the mockup as the target |
| Desktop app | Tauri window around the web UI. The Python server ships as a sidecar program (built with PyInstaller) that Tauri starts and stops. Adds Rust to the build; it is installed only with the owner's OK |
| Who builds | The owner alone, full-time |
| Qt | Dropped. The current Qt app stays available as legacy version 0.4 until 1.0 ships |

Defaults chosen for the smaller gaps (change any of them before phase 0 starts):

| Topic | Default |
| --- | --- |
| Licence | MIT for the app; each engine's licence checked before bundling (MuJoCo Apache-2.0, Pinocchio BSD-2, hpp-fcl BSD-3) |
| Repository | One GitHub repository with the folders in section 3; real account name still to be given |
| Sample robots in 1.0 | Only the industrial arm (1.0 is arms only); the other five arrive with the features that use them |
| Website | Static site built in phase 6, released with 1.0; reads GitHub Releases |
| Emails | With the team server, after 1.0 |
| Language | English only in 1.0 |
| Usage data | None collected; crash reports only if the user sends them |
| Installer signing | Decide in phase 6: Windows and macOS signing certificates cost money each year; unsigned installers show warnings |
| Units | SI inside the core; display units chosen per user |

Rough timeline, one person full-time (estimates, to be revised after phase 0):

| Phase | Weeks |
| --- | --- |
| 0. Foundation | 2 |
| 1. Storage and project model | 3 |
| 2. Kinematics completion | 4 |
| 3. Dynamics | 4 |
| 5. Web UI for arms (with Tauri shell) | 7 |
| 6. Reports, packaging, website, release | 4 |
| **Release 1.0** | **about 24 weeks (6 months)** |

Still open: the GitHub account name, and who hosts the team server when it comes.

## 3. Architecture

```
urdf2dt-core/      pure Python, no UI imports
  model/           URDF parsing, robot model, DH model (existing kernel)
  kinematics/      FK, Jacobian, IK (wraps Pinocchio)
  dynamics/        inertia, gravity, torques (Pinocchio)
  simulation/      time-stepping (MuJoCo), contacts, recording
  collision/       collision pairs, clearance (hpp-fcl)
  analysis/        singularity, manipulability, workspace
  reports/         reproducible report generation
  storage/         SQLite schema and migrations
urdf2dt-api/       FastAPI service exposing core to the UI
urdf2dt-web/       browser UI (TypeScript, three.js viewport)
urdf2dt-desktop/   optional shell that opens the web UI offline
tests/             unit, reference-robot regression, UI smoke tests
```

Rules:

- The core has no UI code, so the GUI, notebooks, scripts, and the paper results all call the same functions.
- Every engine (Pinocchio, MuJoCo, FCL) sits behind an adapter in the core, so it can be swapped or tested with a fake.
- The DH kernel moves into the core unchanged, and its existing tests are kept as regression tests.

## 4. Phases

**First release (1.0):** phases 0–3, the web UI from phase 5 and reports from phase 6, for **robot arms only**. Drones, ROVs, AUVs, wheeled and legged robots, missions and the rest of section 4a–4c come in later releases. This keeps a shippable tool in reach while the larger physics work continues.

Each phase ends with tests passing on all three OS targets and a written acceptance check.

**Phase 0: Foundation (no feature work)**
- Freeze the current behavior with reference outputs for UR5, Panda, and SCARA.
- Create the core package layout and move the DH kernel into it.
- Set up CI on Windows, macOS, and Linux.
- Delete or archive the old environments and historical output folders (needs owner approval).

**Phase 1: Storage and project model**
- SQLite schema: robots, models, sessions, validation runs, reports.
- Migration from current JSON and ZIP projects, with a round-trip test.

**Phase 2: Kinematics completion**
- Inverse kinematics with joint limits and multiple-solution handling.
- Singularity and manipulability metrics.
- Workspace sampling.

**Phase 3: Dynamics**
- Inertia and mass from URDF, with checks for missing or invalid inertial data.
- Gravity compensation and joint torques (inverse dynamics).
- Forward dynamics for given torques.
- Validation against a reference (for example, a published UR5 torque set or a hand-checked two-link case).

**Phase 4: Simulation and collision**
- Time-stepped simulation with playback, pause, and step.
- Collision pairs from the URDF, clearance distances, and a scene with obstacles.
- Recording of trajectories to a file.

**Phase 5: Web UI**
- Viewport (three.js) with robot, frames, and collision display.
- Panels for joints, DH table, FK, IK, dynamics, and simulation.
- Clear number formatting: chosen precision, degree and radian toggle, units on every value.
- Redesigned start screen with only valid recent items.

**Phase 6: Reporting, packaging, and release**
- Reproducible reports (HTML and PDF) that record inputs, versions, and results.
- Desktop shell and installers per OS, built from the same tagged commit.
- Public GitHub README, screenshots, and install guide (draft shown to owner before publishing).

## 4a. Added features

These five features are part of the rebuild. Each lists the phase it belongs to and what it depends on.

| Feature | What it does | Phase | Builds on |
| --- | --- | --- | --- |
| Motion planning | Collision-free paths from start to goal (RRT-Connect, PRM, an optimising planner such as CHOMP), then time-optimal timing (for example TOPP-RA) within joint, velocity and torque limits. Compares planners on the same scene. | 4 | IK (phase 2), collision (phase 4) |
| Trajectory editor | Waypoints on a timeline, spline choice (linear with blends, cubic, quintic), position, velocity and acceleration plots with limit lines. One trajectory is reused by dynamics, simulation and reports. | 2–3 | Kinematics; dynamics for torque checks |
| Parameter sweeps and batch runs | Vary inputs (payload, current, wind, gains) by grid, Monte Carlo or Latin hypercube; run in parallel; compare results in heatmaps, tables and charts; find safe envelopes. | 4 | Simulation, storage (every run saved with its inputs) |
| Sensor simulation | Camera, depth camera, lidar, IMU, GPS, DVL, imaging sonar, pressure depth and force/torque sensors, each with a noise model, mounting frame and rate; readings recorded with the run and optionally published to ROS 2. | 4 | Simulation, environments |
| Import and export formats | Import URDF, xacro (expanded on import), SDF models and worlds, and MJCF. Export URDF, MJCF and the DH table; export data as CSV, MAT or HDF5 with units, app version and input hash. | 1 for import, 6 for data export | Core model; storage |

Mockup screens: Motion planning, Trajectory editor, Studies, Sensors, and the Import and export dialog.

## 4b. More added features

These thirteen features extend the tool into validation against real robots, more vehicle types, outside integration and team review. Phase 7 is new: it comes after the first release, so the core tool can ship first.

**Phase 7: Integration and outreach (after first release)**
- ROS 2 bridge, controller plugins, and the hosted web demo.

| # | Feature | What it does | Phase | Builds on |
| --- | --- | --- | --- | --- |
| 6 | Real-robot data comparison | Load measured logs (ROS 2 bag/MCAP, CSV, MAT, HDF5), map signals to joints, align time automatically, and compare against a simulation run with the same commands. Shows per-joint and tool error, RMS and peak. | 4 | Simulation, import formats, storage |
| 7 | Calibration | Estimate DH parameters, tool frame, friction, or vehicle drag and added mass from measured poses or logs by least squares. Reports values with ±1σ, held-out error, and which parameters can't be identified. Saves a new model version; never overwrites. | 4 | Real-data comparison, version history |
| 8 | Uncertainty analysis | Give inputs distributions (mass, friction, payload, current), run Monte Carlo with a fixed seed, and show mean, 95% bands, chance of exceeding a limit, and which input drives the spread. | 4 | Parameter sweeps (same batch runner) |
| 9 | Benchmark suite | A fixed set of cases with known answers (closed-form FK, energy conservation, hover thrust, drag decay, published sea-trial data) that runs in CI on every change and on all three OS targets. Results ship with each release. | 0 onward, grows each phase | Reference outputs from phase 0 |
| 10 | Mission planner (drones, AUVs) | Survey patterns (lawnmower, spiral, orbit) and waypoints on a map, depth or altitude profile, no-go zones, and an estimate of distance, time, energy and battery before running. Exports a mission file. | 4 | Vehicle simulation, terrain import |
| 11 | Terrain and seabed import | Import GeoTIFF, XYZ, ASCII grid, height-map images and meshes; set resolution, crop, material and friction; add current fields. Saved to the team library for reuse. | 4 | Simulation environments, storage |
| 12 | Mobile robots (wheeled, legged) | Wheeled (differential, skid-steer) and legged (quadruped) robots in the simulator, with slope, ground friction and terrain; reports slip, tip-over margin, cost of transport and joint load. | 4 | MuJoCo contact model, terrain import |
| 13 | ROS 2 bridge | Publish odometry, IMU, camera, TF and clock from the simulation and subscribe to commands, with namespace and quality-of-service settings. | 7 | Sensor simulation, controller plugins |
| 14 | Python scripting console and API | A public `urdf2dt` Python package used by the app itself: open projects, run IK, plan, simulate, save runs. Works in an in-app editor, Jupyter and the command line. UI actions are recorded as Python lines. | 1 for the API, 5 for the console | Core library, storage |
| 15 | Controller plugins | Users add their own controllers in Python (or compiled C++) by implementing one `compute(state, target, dt)` method. Plugins run in a separate process with a time budget; a missed deadline stops the run and is reported. | 4 for the interface, 7 for C++ | Simulation |
| 16 | Comments and review | Comments attached to a model version or parameter, a reviewer, and approve or request changes. Approvals are recorded in the audit log. | 6 | Accounts, team database |
| 17 | Version history | Every saved model is a version. Compare any two versions parameter by parameter, see which checks were re-run, and restore an old one. | 1 for storage, 6 for the UI | Storage (models stored immutably with a hash) |
| 18 | Hosted web demo | A read-only public page with sample robots: move joints, see the DH table and tool pose. No sign-in, nothing saved. Links to the paper, source and full app. | 7 | Web UI, core library compiled or served for the browser |

Mockup screens: Validation (Real-data comparison, Calibration, Uncertainty, Benchmarks), Mission, Environment, Simulation (now with Wheeled and Legged), Integrate (ROS 2 and controllers, Python scripting), Review and history, and the Web demo. The main navigation gains Validation and Integrate.

## 4c. Changes from the review

**Core**
- Move from a serial chain to a kinematic tree, and add Modified DH and product-of-exponentials (phase 1–2).
- Validate the hydrodynamics and rotor modules against published data before they are offered to users; until then they are labelled "experimental" in the UI (phase 4, benchmark suite).

**New features**

| Feature | What it does | Phase |
| --- | --- | --- |
| Robot on a vehicle | An arm mounted on an ROV, rover or drone; the arm's motion moves the vehicle and the vehicle's motion disturbs the arm. | 4 |
| Power models | Battery, motor, thruster and propeller curves, so missions and runs report energy, current and endurance. | 4 |
| Tether model | ROV tether as a segmented cable with drag, length and tension limits. | 4 |
| Control design | Linearise around a pose or trim point, then step response, Bode plot, stability margins and gain tuning, with results sent to the simulation controller. | 4 |
| Grasping and payloads | Contact-based grasp, payload attached on grip, mass properties update during the run. | 4 |
| Job queue | Long runs (sweeps, Monte Carlo, calibration) run in the background with progress, cancel, retry and a notice when done; local or on a team worker. | 4 |
| Everyday basics | Undo and redo, autosave with crash recovery, a command palette (Ctrl K) and keyboard shortcuts, sample projects and a guided first-run tour. | 5 |

**UI**
- Group the main menu into four: **Model** (Workspace, Kinematics, Dynamics), **Simulate** (Motion, Simulation, Studies), **Verify** (Analysis, Validation) and **Share** (Reports, Review, Integrate).
- One sub-tab style everywhere: a bar under the header.
- Every screen has designed empty, loading, error and failed-run states.
- Light theme as well as dark, and a layout for laptops and tablets down to 1024 px wide.

**Current-app bugs, kept as regression tests in the rebuild**
- Recent-files list shows "unavailable" entries with paths from other computers: show only items that exist, and offer to remove missing ones.
- DH table rounds to 3 decimals (0.0825 shows as -0.083): user-chosen precision, 4 decimals by default.
- Link count shown as 12 in one place and 14 in another: one count, from one function, with a note on which links are counted.
- Joint angles in radians only: degree and radian toggle.

Mockup screens: grouped menu on every screen; new boards for the menus, command palette, job queue, screen states, control design, first-run tour, light theme and tablet layout; Simulation gains mounted arm, tether, grasp and power settings.

## 4d. Pages added after the page review

| Page | What it does | Phase |
| --- | --- | --- |
| Robot structure editor | Tree of links and joints; edit joint type, axis, limits and effort; mass, centre of mass and inertia with a physical-validity check and an estimate from mesh and density; visual and collision shapes. Every edit is a new model version. | 1–2 |
| Vehicle setup | Thruster or rotor layout and curves, hydrodynamic coefficients (with their source: published or calibrated), power supply or battery, tether length, segments and breaking load. | 4 |
| Scene editor | Add boxes, cylinders, meshes, tables and shelves; move, rotate and scale with snapping; mass, friction and static or dynamic behaviour; overlap check; save to the library; export to SDF world and MJCF. | 4 |
| DH conventions | Standard DH, Modified DH and product of exponentials side by side for the same robot, with a pose-agreement check and export as CSV, LaTeX or Python. | 2 |
| Compare runs | Up to four runs on one chart, aligned by time or path distance, with a side-by-side metrics table. | 4 |
| Project library | All projects, robots, scenes, environments, runs, reports and controllers, filtered by owner; storage use; missing files offered "locate" or "remove". | 1 |
| Sync conflict | Shows both offline versions, takes one-sided changes automatically, asks only about values both people changed, and creates the next version or keeps both. | 1 (storage), 5 (UI) |
| Plugin manager | Install from file or Git, turn on or off, update, see permissions (network, files, time and memory budget); plugins that miss their deadline are turned off with a log. | 4 |
| Reset password and verify email | Reset link valid 30 minutes, password strength check, other devices signed out after a change; 6-digit email code after sign-up, with "use offline for now". | 5 |
| Help and shortcuts | Searchable guides, keyboard shortcut list (changeable in Settings), restart the tour, report a problem. | 5 |
| Notifications | Panel from the header bell: job results, comments, approvals, sync conflicts and updates, filterable. | 5 |
| Audit log | Read-only record of approvals, versions, permission changes and sign-ins, with export; visible to admins and reviewers. | 6 |
| About and updates | Version, commit, update check and install, engine and library licences, citation, copy details for a bug report. | 6 |
| Phone view | Read-only: running jobs, latest run, approvals and reports, with a bottom tab bar. | 6 |

Mockup screens: three new rows with these 14 pages. The header gains a notifications bell; the Model group gains a tab bar (Workspace, Structure, Vehicle setup, DH conventions, Kinematics, Dynamics); Scene, Compare runs, Sync conflicts and Plugins are added to their groups' tab bars; "Forgot password?" on Sign in opens the reset page.

## 4e. Website, emails, database and sample robots

**Website** (static site, built from the repo on each release):
- Home page: what the app does, the six sample robots, download button for the visitor's system, link to the source code, latest releases.
- Download page: files for Windows (installer, portable zip), macOS (Apple silicon, Intel), Linux (AppImage, .deb) and the Python package, each with size and SHA-256; full version list with stable and beta channels; release notes; upgrade note for 0.4 projects.
- Releases come from GitHub Releases; the page reads `releases` and `release_files`. No account is needed to download, and download counts keep no IP address.

**Emails** (sent by the team server; every send is recorded in `emails`):

| Email | Sent when | Expires |
| --- | --- | --- |
| Confirm your email (6-digit code) | After sign up | 15 minutes |
| Welcome | After the email is confirmed | — |
| Sign-in link | Sign in without a password | 10 minutes, one use |
| New sign-in | Sign in from an unknown device | — |
| Reset password | Forgot password | 30 minutes |
| Download link | Asked for on the website | — |
| New version | New stable release, opt-in | — |
| Team invitation | Invited to a team | 7 days |

Codes and links are stored only as hashes in `email_tokens`. Account emails can't be turned off; news and release emails are opt-in.

**Database tables**
- Team server (PostgreSQL): `users`, `sessions`, `email_tokens`, `emails`, `teams`, `team_members`, `projects`, `robots`, `model_versions` (never changed), `runs`, `reports`, `audit_log` (append only).
- This computer (SQLite): a copy of the user's projects plus `sample_robots` and `sync_queue`.
- Website: `releases`, `release_files`.
- Model files and report files are stored by content hash.

**Built-in sample robots** (shipped with the app, work offline; opening one makes a copy):

| Robot | Kind | Main use |
| --- | --- | --- |
| Industrial arm | 6 joints, fixed base | Kinematics, DH, planning |
| Humanoid | 2 legs, about 28 joints | Balance, contact, whole-body dynamics |
| Robot dog | 4 legs, 12 joints | Gaits, rough terrain |
| ROV | 8 thrusters, tether | Hydrodynamics, station keeping |
| Drone | Quadrotor | Rotor models, wind, missions |
| Rover | 6 wheels, rocker-bogie | Terrain, wheel contact |

Each ships as URDF plus MJCF with its licence. Samples must come from permissively licensed sources or be made for the project, and each needs a test that it loads and simulates for 10 s without errors.

Phases: website in phase 6 (with 1.0); the arm sample in phase 0 (it is also a reference robot); the other five samples with their features after 1.0; emails and team tables with the team server after 1.0; local SQLite tables in phase 1.

Mockup screens: website home, download and versions, emails, database tables, sample robots.

## 5. Acceptance checks

- Every phase has reference-robot tests that compare outputs to stored expected values.
- Numerical results show their precision and tolerance.
- The same input produces the same outputs on all three OS targets.
- A new user can install and open a sample robot in under ten minutes, using only the README.

## 6. Risks

- **Engine licenses and versions:** check each engine's license before bundling it in installers.
- **Scope size:** the plan now has more than 25 features. Release 1.0 is arms only (section 4); everything else waits until 1.0 ships.
- **Own physics code:** hydrodynamics, rotor and tether models are written by us, not taken from an engine. They stay labelled experimental until their benchmarks pass.
- **Team database cost and hosting:** not yet decided.
- **Validation gap:** dynamics results need an external reference, not only self-consistency.
- **Web UI performance:** large meshes need level-of-detail or simplified collision shapes.

## 7. Immediate next steps

1. Give the GitHub account name, and confirm or change the defaults in section 2.
2. Start phase 0 with the agent prompt in `docs/AGENT_PROMPT.md`: reference snapshots for the three reference robots first.
3. Approve the environment and output cleanup list before anything is deleted.
4. Approve installing Rust when the Tauri shell is started (phase 5).
