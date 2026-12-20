"""Mesh simplification for the viewer (plan 4f.7): budget respected, bounds kept, small meshes untouched."""

import numpy as np
import pytest

from urdf2dt_api.meshes import read_stl, simplify, write_stl


def _sphere(rings: int = 200, segments: int = 200, radius: float = 0.3) -> np.ndarray:
    theta = np.linspace(0.0, np.pi, rings + 1)
    phi = np.linspace(0.0, 2 * np.pi, segments + 1)
    t, p = np.meshgrid(theta, phi, indexing="ij")
    grid = np.stack([radius * np.sin(t) * np.cos(p), radius * np.sin(t) * np.sin(p), radius * np.cos(t)], axis=-1)
    a, b = grid[:-1, :-1], grid[1:, :-1]
    c, d = grid[1:, 1:], grid[:-1, 1:]
    return np.concatenate([np.stack([a, b, c], axis=2).reshape(-1, 3, 3),
                           np.stack([a, c, d], axis=2).reshape(-1, 3, 3)])


def test_binary_stl_round_trip():
    tri = _sphere(10, 12)
    back = read_stl(write_stl(tri))
    assert back.shape == tri.shape
    assert np.allclose(back, tri.astype(np.float32), atol=1e-6)


def test_ascii_stl_is_read():
    text = "solid t\n facet normal 0 0 1\n  outer loop\n   vertex 0 0 0\n   vertex 1 0 0\n   vertex 0 1 0\n  endloop\n endfacet\nendsolid\n"
    assert read_stl(text.encode()).shape == (1, 3, 3)


def test_small_mesh_is_returned_unchanged():
    tri = _sphere(10, 12)
    assert simplify(tri, max_triangles=10_000) is tri


@pytest.mark.parametrize("budget", [2_000, 20_000])
def test_large_mesh_is_reduced_within_budget_and_bounds(budget):
    tri = _sphere(200, 200)          # about 80,000 triangles
    small = simplify(tri, budget)
    assert 0 < len(small) <= budget
    lo_big, hi_big = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    lo, hi = small.reshape(-1, 3).min(0), small.reshape(-1, 3).max(0)
    assert np.all(np.abs(lo - lo_big) < 0.05) and np.all(np.abs(hi - hi_big) < 0.05)


def test_garbage_is_refused():
    with pytest.raises(ValueError):
        read_stl(b"not a mesh at all")
