# Contributing

URDF2DT includes the serial parser/solver, constrained editor, native and notebook
interfaces, sampled FK validation, persistence and hosted CI. Start with
[HANDOFF.md](HANDOFF.md) for integration contracts, fixture development, dependency
maintenance and release procedures. Use the README for setup; stage notes retain
historical evidence and unresolved inputs.

## Changes

Keep changes focused on the current development stage. Include a description of
the problem, resulting behavior, relevant validation, and any remaining limits.
Update the stage record alongside code. Do not describe planned capabilities as
implemented or reference comparisons as passing without measured evidence.

## Environment

Development and CI use one locked Python 3.12 environment, `.venv312`, built from
`requirements/py312-full.lock.txt` (phase 1, step 1). The lock file is generated from
`requirements/py312-full.in`, which points at `pyproject.toml` extras `dev`, `research`,
`desktop` and `ui`, plus `ipywidgets` and `pythreejs`:

```powershell
uv pip compile requirements/py312-full.in --universal --python-version 3.12 -o requirements/py312-full.lock.txt
```

Install it with `python -m pip install -r requirements/py312-full.lock.txt` followed by
`python -m pip install --no-deps -e .`. Do not link an environment to another one's
packages (the old `.venv-new` was linked to `.venv` through a `.pth` file). CI on Python
3.12 installs the same lock; the Python 3.10 job installs `.[dev,research]` unlocked
because the lock is 3.12 only.

`.venv` and `.venv-new` are older environments kept for reference. They are not used by
tests, CI or scripts any more.

## Architecture

- Keep geometry, editor state, and FK validation independent of notebook widgets.
- Preserve automatic DH output as an immutable baseline.
- Put robot-specific reference data in fixtures, with its source and license.
- Centralize numerical thresholds and record the values used in validation.
- Test meaningful mathematical and state-transition invariants, including failure
  behavior and preservation of accepted state after rejected edits.
- Validate URDF input with an XML parser that rejects external entities.

## Research evidence

Record reference provenance, joint/frame conventions, configuration, sampling
seed, and validation results. Resolve reference disagreements before dependent
work. Do not copy third-party implementations without checking their licenses.

## Current limitations

The source release candidate is verified; standalone Windows packaging, reference
reconciliation and advisor acceptance remain open. Global FK is sampled evidence,
not a formal proof. The project owner selected MIT licensing in Stage 23; see
LICENSE. Preserve third-party fixture/runtime attribution and complete packaged
dependency and clean-PC checks before final distribution.
