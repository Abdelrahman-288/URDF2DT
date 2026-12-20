# urdf2dt-api

Local FastAPI service over `urdf2dt` (plan section 3, phase 5). The web UI in `urdf2dt-web/` calls it.

Run it (from the repository root, with `.venv312` active):

```powershell
python -m urdf2dt_api --port 8765
```

It listens on `127.0.0.1` only. Interactive docs: `http://127.0.0.1:8765/docs`.

Units are SI everywhere and every response has a `units` entry: metres, radians (or metres for prismatic joints), kg m^2, N m, rad/s^2.

| Method and path | Purpose |
| --- | --- |
| `GET /api/health` | Status and open robot count |
| `GET /api/samples` | Built-in sample robots (1.0: the industrial arm) |
| `POST /api/robots` | Open a sample (`{"sample": "ur5"}`) or a `.urdf`/`.xml` path; optional `base`, `tip` |
| `GET /api/robots/{id}` | Summary: DOF, joint names and limits, link count, warnings, inertia issues |
| `GET /api/robots/{id}/tree` | Links, joints (origin, axis, limit, type), roots and the chain |
| `GET /api/robots/{id}/dh?precision=4` | Standard DH rows, with display strings at the chosen precision |
| `POST /api/robots/{id}/fk` | Tool pose from `q` (matrix, position, roll-pitch-yaw) |
| `POST /api/robots/{id}/jacobian` | 6 x n geometric Jacobian |
| `POST /api/robots/{id}/ik` | Inverse kinematics: target 4x4, optional seed, `position_only` |
| `POST /api/robots/{id}/manipulability` | Yoshikawa measure, condition number, singularity flag |
| `POST /api/robots/{id}/workspace` | Workspace sample (up to 100,000) with a capped point cloud |
| `POST /api/robots/{id}/dynamics` | Mass matrix, gravity, Coriolis; inverse dynamics if `qdd`, forward if `tau` |
| `POST /api/projects/save` | Save the robot's URDF and pose to a SQLite project file |
| `POST /api/projects/open` | Reopen a saved project by `session_id` |
| `POST /api/files/check` | Which of the given paths still exist (recent items) |

Errors: `{"error": {"code": ..., "message": ...}}` with 404 (unknown robot, sample or file), 422 (bad input, invalid URDF, singular mass matrix).

Robots live in memory for the life of the process; ids are `r1`, `r2`, ... Projects are the only things written to disk.
