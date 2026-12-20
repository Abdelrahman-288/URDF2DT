# urdf2dt-web

Browser UI for URDF2DT 1.0 (phase 5): Vite, TypeScript and three.js. It talks only to `urdf2dt-api` on 127.0.0.1.

Screens (1.0): Start, Workspace (3D viewport, joints, DH table), Structure (read only), Kinematics, Dynamics, Analysis, Settings. The menu groups are Model, Simulate, Verify and Share; Simulate and Share show "after 1.0" and do not link anywhere.

Design: Night Blue palette and the screens in `docs/design/mockup/` (reference only). Light theme, 1024 px minimum width.

## Run

Install once (Node 20 or later):

```powershell
cd urdf2dt-web
npm install
```

Start the API and the UI together from the repository root:

```powershell
python scripts/dev.py
```

Then open http://127.0.0.1:5173 . The API docs are at http://127.0.0.1:8765/docs .

## Check

```powershell
npm run typecheck
npm test          # Vitest (jsdom)
npm run build     # type check, then the production bundle in dist/
```

## Must-haves (plan 4c) and where they live

| Requirement | Where |
| --- | --- |
| Precision (default 4) and degree/radian toggle | `src/lib/format.ts`, `src/lib/settings.ts`, Settings screen |
| Units on every value; one link count from the API | `src/views/*`, `link_count` from `urdf2dt.counts` |
| Designed empty, loading, error and warning states | `src/ui/dom.ts` (`stateBlock`), `src/views/context.ts` |
| Undo and redo (joint poses) | `src/state/history.ts`, `src/state/session.ts` |
| Autosave and crash recovery | `src/lib/recovery.ts`, banner in `src/app.ts` |
| Command palette (Ctrl K) and shortcuts | `src/lib/commands.ts`, `src/ui/palette.ts` |
| Recent items: existing only, remove missing | `src/lib/recent.ts`, `src/views/start.ts` |
| Light theme, layout to 1024 px | `src/styles.css` |
| Meshes over the size limit are simplified | API: `urdf2dt-api/urdf2dt_api/meshes.py` |

## Not in 1.0

Accounts, sync, simulation, vehicles, reports and the team review. Their menu entries are visible but disabled.
