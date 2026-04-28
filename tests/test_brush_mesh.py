from __future__ import annotations

from pathlib import Path

import numpy as np

from trenchbridge.mesh.brush import build_world_mesh
from trenchbridge.trenchbroom.map_parser import parse_map_file


def test_build_world_mesh_from_fixture_box() -> None:
    map_file = parse_map_file(Path("examples/box.map"))

    mesh = build_world_mesh(map_file)

    assert mesh.vertices.shape == (24, 3)
    assert mesh.indices.shape == (12, 3)
    assert mesh.triangle_count == 12
    assert tuple(material.name for material in mesh.materials) == ("example", "metal")
    np.testing.assert_allclose(mesh.vertices.min(axis=0), [-64.0, -64.0, -64.0])
    np.testing.assert_allclose(mesh.vertices.max(axis=0), [64.0, 64.0, 64.0])


def test_build_world_mesh_preserves_face_uv_axes() -> None:
    map_file = parse_map_file(Path("examples/box.map"))

    mesh = build_world_mesh(map_file)

    first_face_uvs = mesh.uvs[:4]

    assert len({tuple(uv) for uv in first_face_uvs}) == 4
    assert np.any(first_face_uvs < 0.0)
    assert np.any(first_face_uvs > 0.0)