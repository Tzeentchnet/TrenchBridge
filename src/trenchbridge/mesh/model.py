from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


FloatArray = NDArray[np.float64]
IndexArray = NDArray[np.int32]


@dataclass(frozen=True)
class MaterialSlot:
    name: str
    shader_path: str | None = None


@dataclass(frozen=True)
class Mesh:
    vertices: FloatArray
    normals: FloatArray
    uvs: FloatArray
    indices: IndexArray
    material_indices: IndexArray
    materials: tuple[MaterialSlot, ...]

    def __post_init__(self) -> None:
        if self.vertices.ndim != 2 or self.vertices.shape[1] != 3:
            raise ValueError("vertices must be an Nx3 array")
        if self.normals.shape != self.vertices.shape:
            raise ValueError("normals must match vertices")
        if self.uvs.ndim != 2 or self.uvs.shape[1] != 2 or self.uvs.shape[0] != self.vertices.shape[0]:
            raise ValueError("uvs must be an Nx2 array matching vertices")
        if self.indices.ndim != 2 or self.indices.shape[1] != 3:
            raise ValueError("indices must be an Nx3 triangle array")
        if self.material_indices.shape != (self.indices.shape[0],):
            raise ValueError("material_indices must contain one entry per triangle")

    @property
    def triangle_count(self) -> int:
        return int(self.indices.shape[0])


def make_box_mesh(size: float = 128.0, material_name: str = "example") -> Mesh:
    half = size / 2.0
    vertices = np.array(
        [
            [-half, -half, -half], [half, -half, -half], [half, half, -half], [-half, half, -half],
            [-half, -half, half], [half, -half, half], [half, half, half], [-half, half, half],
        ],
        dtype=np.float64,
    )
    indices = np.array(
        [
            [0, 2, 1], [0, 3, 2],
            [4, 5, 6], [4, 6, 7],
            [0, 1, 5], [0, 5, 4],
            [1, 2, 6], [1, 6, 5],
            [2, 3, 7], [2, 7, 6],
            [3, 0, 4], [3, 4, 7],
        ],
        dtype=np.int32,
    )
    normals = np.zeros_like(vertices)
    for triangle in indices:
        v0, v1, v2 = vertices[triangle]
        normal = np.cross(v1 - v0, v2 - v0)
        normal /= np.linalg.norm(normal)
        normals[triangle] += normal
    lengths = np.linalg.norm(normals, axis=1)
    normals = normals / lengths[:, None]
    uvs = np.zeros((vertices.shape[0], 2), dtype=np.float64)
    material_indices = np.zeros(indices.shape[0], dtype=np.int32)
    return Mesh(vertices=vertices, normals=normals, uvs=uvs, indices=indices, material_indices=material_indices, materials=(MaterialSlot(material_name),))