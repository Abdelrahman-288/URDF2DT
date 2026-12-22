"""STL reading and simplification for the viewer (plan 4f.7: large meshes are simplified).

Simplification is vertex clustering: vertices are snapped to a grid, each cell becomes one vertex,
and triangles that collapse are dropped. Cell size is halved until the result fits the budget.
shortcut: vertex clustering keeps sharp edges poorly, fine for display only; not for measurement.
"""

from __future__ import annotations

import re
import struct

import numpy as np

MAX_TRIANGLES = 20_000

_ASCII_VERTEX = re.compile(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)")


def read_stl(content: bytes) -> np.ndarray:
    """Triangles as an (N, 3, 3) float array from a binary or ASCII STL file."""
    if len(content) >= 84:
        (count,) = struct.unpack_from("<I", content, 80)
        if 84 + 50 * count == len(content):
            dtype = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
            return np.frombuffer(content, dtype=dtype, count=count, offset=84)["v"].astype(float)
    values = [float(v) for v in _ASCII_VERTEX.findall(content) for v in v]
    if not values or len(values) % 9:
        raise ValueError("not a readable STL file")
    return np.asarray(values, dtype=float).reshape(-1, 3, 3)


def write_stl(triangles: np.ndarray) -> bytes:
    """Binary STL with unit face normals; zero normals would make viewers shade the mesh black."""
    count = len(triangles)
    dtype = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    records = np.zeros(count, dtype=dtype)
    records["v"] = triangles
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    length = np.linalg.norm(normals, axis=1, keepdims=True)
    records["normal"] = np.divide(normals, length, out=np.zeros_like(normals), where=length > 0)
    return b"urdf2dt simplified".ljust(80, b" ") + struct.pack("<I", count) + records.tobytes()


def simplify(triangles: np.ndarray, max_triangles: int = MAX_TRIANGLES, cells: int = 1024) -> np.ndarray:
    """Vertex clustering until at most ``max_triangles`` remain; inputs under the budget are returned as is.

    ``cells`` is how many cells the longest side starts with; fewer is quicker for a small budget.
    """
    if len(triangles) <= max_triangles:
        return triangles
    verts = triangles.reshape(-1, 3)
    low = verts.min(axis=0)
    extent = float(np.max(verts.max(axis=0) - low))
    if extent <= 0.0:
        return triangles[:0]
    cell = extent / cells
    while True:
        keys = np.floor((verts - low) / cell).astype(np.int64)
        side = int(keys.max()) + 1  # one number per cell sorts like (x, y, z) and is much quicker
        _, inverse = np.unique((keys[:, 0] * side + keys[:, 1]) * side + keys[:, 2], return_inverse=True)
        inverse = inverse.reshape(-1)
        counts = np.bincount(inverse).astype(float)
        centres = np.stack([np.bincount(inverse, weights=verts[:, k]) for k in range(3)], axis=1) / counts[:, None]
        idx = inverse.reshape(-1, 3)
        keep = (idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])
        result = centres[idx[keep]]
        if len(result) <= max_triangles or cell > extent:
            return result
        cell *= 1.25


def _normals_of_binary(content: bytes) -> np.ndarray:
    """Face normals stored in a binary STL (used by tests)."""
    (count,) = struct.unpack_from("<I", content, 80)
    dtype = np.dtype([("normal", "<f4", 3), ("v", "<f4", (3, 3)), ("attr", "<u2")])
    return np.frombuffer(content, dtype=dtype, count=count, offset=84)["normal"].astype(float)
