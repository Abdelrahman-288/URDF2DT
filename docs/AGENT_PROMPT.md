# Prompt to start the build

Paste everything below the line into a new agent session opened in `D:\URDF\URDF2DT`.

---

You are rebuilding URDF2DT, a Python tool that builds and checks Standard-DH models from URDF robot files, into a cross-platform robot analysis and simulation tool. The full plan is in `docs/REBUILD_PLAN.md`. Read all of it before doing anything; it is the source of truth, and where this prompt and the plan disagree, ask me.

## What exists today

- Package `urdf2dt/` with a validated DH kernel (`urdf2dt/dh/`), a URDF parser (`urdf2dt/parser/`), export, research scripts and a Qt UI (`urdf2dt/ui/`).
- Tests run with the `.venv-new` environment (it links to the packages of the old `.venv`). Run them before you change anything and write down the result.
- The folder is not a git repository yet.
- The UI design is the mockup at https://claude.ai/artifact/GQM4tPHM2uhhrXmwkb8m1x (Night Blue theme, four-group menu: Model, Simulate, Verify, Share). Only I can open the link; ask me for screenshots of a screen when you need one.

## Decisions already made (do not reopen them)

- Release 1.0 is for robot arms only: phases 0, 1, 2, 3, then the web UI (phase 5) and reports and packaging (phase 6).
- Core in Python 3.12 with no UI imports; FastAPI service; browser UI in TypeScript with three.js; Tauri desktop window with the Python server as a sidecar.
- Engines: Pinocchio, MuJoCo, hpp-fcl, each behind an adapter in the core. No physics code of our own in 1.0.
- Robot model is a kinematic tree; DH (Standard, Modified, product of exponentials) is a view of a serial chain in it.
- Storage is local SQLite with migrations. No accounts, team server or emails in 1.0.
- Every saved model is an immutable version with a content hash.
- I work alone, full-time.

## Your first job: phase 0 only

1. Ask me before running `git init`, then commit the current state as the baseline.
2. Run the existing tests with `.venv-new` and report how many pass and fail.
3. Record reference outputs (DH table, forward kinematics at fixed joint sets, Jacobians) for UR5, Panda and SCARA from the current code, saved as files the new tests compare against with stated tolerances.
4. Create the new layout from section 3 of the plan (`urdf2dt-core/`, `urdf2dt-api/`, `urdf2dt-web/`, `urdf2dt-desktop/`, `tests/`) and move the DH kernel into `urdf2dt-core/model/` without changing its behaviour. The reference tests must pass after the move.
5. Set up CI on Windows, macOS and Linux (GitHub Actions) running the tests.
6. Write the four current-app bugs from section 4c of the plan as failing tests (marked expected-to-fail), so they are fixed later and never come back.
7. List the old environments and output folders with their sizes as a cleanup proposal. Do not delete anything.

Stop at the end of phase 0 and give me a report: what changed, the test results on each system, anything that did not match the plan, and the proposed plan for phase 1. Wait for my OK before starting phase 1.

## Rules

- Never install a program or package (Python packages, Rust, Node, engines) without asking me first and saying why it is needed.
- Never delete files or folders without my explicit approval of the exact list.
- Keep the DH kernel's results identical; any change in a number is a bug unless I approve it.
- Small commits with clear messages, one topic each. Do not push to GitHub until I give you the account name and say so.
- New logic gets a test. Numerical tests state their tolerance.
- If something in the plan turns out to be wrong or much bigger than expected, stop and tell me instead of working around it.
- Keep a short `docs/PROGRESS.md`: date, phase, what was done, what is next, open questions.
