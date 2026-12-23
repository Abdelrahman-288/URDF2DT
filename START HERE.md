# URDF2DT project home

Your maintained project folder is:

`URDF2DT`

## Run the application

Download the app for Windows, macOS or Linux from the
[download page](https://abdelrahman-288.github.io/URDF2DT/).
In this folder, **Launch URDF2DT.cmd** opens `dist/URDF2DT/URDF2DT.exe` if it has been built
(see `urdf2dt-desktop/BUILD.md`), and otherwise the old 0.4 app in `Windows Application/`.

## Where everything belongs

| Location | Purpose |
| --- | --- |
| `Windows Application/` | The old 0.4 Windows application, kept for reference. |
| `User Manual/URDF2DT_User_Manual.pdf` | Illustrated manual to read or send to your doctor. |
| `User Manual/URDF2DT_User_Manual.docx` | Editable manual. |
| `robots/` | Robot descriptions and body assets, including your local collection. |
| `Project Report/` | Research report material. |
| `urdf2dt-core/`, `urdf2dt-api/`, `urdf2dt-web/`, `urdf2dt-desktop/`, `tests/`, `scripts/` | Maintained source, tests and build tooling. |
| `docs/` | Project plan, technical documentation and release records. |
| `outputs/sessions/` | Existing saved sessions; keep these as user data. |
| `outputs/tmp/` | Historical worktrees, build environments and temporary verification files. Not the maintained source. |

## Which version is current?

**1.1.0.** See `CHANGELOG.md` for what is in it, and `urdf2dt-desktop/BUILD.md` to build it yourself.
The manual in `User Manual/` describes 1.1.0; the `.txt` notes beside it are about the old 0.4 app.

## Try the curated robots

Open `robots/curated/index.html` for pictures, exercises and expected FK answers.
In the application, use **Browse** and choose a file in that collection. The
collection contains a serial arm, SCARA and a
two-branch robot, all with self-contained solid bodies and MIT asset licences.

## Send the application to someone

Send the link to the [download page](https://abdelrahman-288.github.io/URDF2DT/).
The robots in your own collection are not in the setup files; send a robot's folder
with its meshes separately.

## Older copies

Folders named `URDF2DT-*` in Downloads are earlier extracted deliveries and
verification workspaces. They are not the maintained project. Historical copies
and worktrees were preserved to avoid breaking references or losing local files.
Use the launcher in this project root for everyday use.

The consolidation backup is `outputs/tmp/location-consolidation-backup`.
Your local editor settings, notebook changes, robot collection, report and manual
were preserved. The root plan was updated to the newer retained plan, which includes
the previous local plan text plus subsequent Stage 23 additions.

## Future updates

Make source changes in this project root. Pushing a version tag such as `v1.1.1`
builds, tests and publishes the setup files; it needs notes in `docs/releases/`.
Do not make Downloads a second development location.
