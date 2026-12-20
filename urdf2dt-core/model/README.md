# model

The kinematic tree model lives inside the package at `urdf2dt-core/urdf2dt/model/`
(phase 1 step 2): `KinematicTree`, `TreeJoint`, `Mimic`, and `URDFTreeError`, loaded by
`urdf2dt/parser/urdf_tree.py`. It stays inside the package so the `urdf2dt` import name and
packaging do not change. This folder keeps no code.
