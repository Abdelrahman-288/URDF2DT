"""Kinematic tree model (phase 1 step 2): links, joints, branches, mimic joints, several roots.

Load with ``urdf2dt.parser.urdf_tree.load_tree``; read a serial chain with
``KinematicTree.serial_document`` to feed the existing DH kernel.
"""

from urdf2dt.model.tree import KinematicTree, Mimic, TreeJoint, URDFTreeError

__all__ = ["KinematicTree", "Mimic", "TreeJoint", "URDFTreeError"]
