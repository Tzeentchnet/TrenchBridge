from __future__ import annotations

from dataclasses import dataclass

import itertools

import numpy as np

from trenchbridge.mesh.model import Mesh, MaterialSlot
from trenchbridge.trenchbroom.map_parser import Brush, BrushFace, MapFile


class BrushBuildError(ValueError):
    pass


@dataclass(frozen=True)
class Plane:
    normal: np.ndarray
    distance: float


def build_world_mesh(map_file: MapFile) -> Mesh:
    materials = tuple(MaterialSlot(texture) for texture in sorted(map_file.textures))
    material_indices = {material.name: index for index, material in enumerate(materials)}
    vertices: list[np.ndarray] = []
    normals: list[np.ndarray] = []
    uvs: list[tuple[float, float]] = []
    indices: list[tuple[int, int, int]] = []
    triangle_materials: list[int] = []

    for entity in map_file.entities:
        for brush in entity.brushes:
            _append_brush_mesh(brush, material_indices, vertices, normals, uvs, indices, triangle_materials)

    if not vertices:
        raise BrushBuildError("map contains no brush geometry")

    return Mesh(
        vertices=np.asarray(vertices, dtype=np.float64),
        normals=np.asarray(normals, dtype=np.float64),
        uvs=np.asarray(uvs, dtype=np.float64),
        indices=np.asarray(indices, dtype=np.int32),
        material_indices=np.asarray(triangle_materials, dtype=np.int32),
        materials=materials,
    )


def _append_brush_mesh(
    brush: Brush,
    material_indices: dict[str, int],
    vertices: list[np.ndarray],
    normals: list[np.ndarray],
    uvs: list[tuple[float, float]],
    indices: list[tuple[int, int, int]],
    triangle_materials: list[int],
) -> None:
    planes = [_plane_from_face(face) for face in brush.faces]
    brush_points = _intersect_brush_planes(planes)
    if not brush_points:
        raise BrushBuildError("brush produced no convex intersection points")

    for face, plane in zip(brush.faces, planes, strict=True):
        polygon = _face_polygon(face, plane, brush_points)
        if len(polygon) < 3:
            continue
        base_index = len(vertices)
        for vertex in polygon:
            vertices.append(vertex)
            normals.append(plane.normal)
            uvs.append(_face_uv(face, vertex))
        material_index = material_indices[face.texture]
        for offset in range(1, len(polygon) - 1):
            indices.append((base_index, base_index + offset, base_index + offset + 1))
            triangle_materials.append(material_index)


def _plane_from_face(face: BrushFace) -> Plane:
    p1, p2, p3 = (np.asarray(point, dtype=np.float64) for point in face.plane_points)
    normal = np.cross(p2 - p1, p3 - p1)
    length = np.linalg.norm(normal)
    if length == 0.0:
        raise BrushBuildError(f"degenerate face plane for texture {face.texture}")
    normal = normal / length
    return Plane(normal=normal, distance=float(np.dot(normal, p1)))


def _intersect_brush_planes(planes: list[Plane], epsilon: float = 1e-5) -> list[np.ndarray]:
    points: list[np.ndarray] = []
    for plane_a, plane_b, plane_c in itertools.combinations(planes, 3):
        matrix = np.vstack([plane_a.normal, plane_b.normal, plane_c.normal])
        determinant = np.linalg.det(matrix)
        if abs(determinant) < epsilon:
            continue
        point = np.linalg.solve(matrix, np.array([plane_a.distance, plane_b.distance, plane_c.distance], dtype=np.float64))
        if all(float(np.dot(plane.normal, point)) <= plane.distance + epsilon for plane in planes):
            _append_unique_point(points, point, epsilon)
    return points


def _append_unique_point(points: list[np.ndarray], point: np.ndarray, epsilon: float) -> None:
    if not any(np.linalg.norm(existing - point) <= epsilon for existing in points):
        points.append(point)


def _face_polygon(face: BrushFace, plane: Plane, brush_points: list[np.ndarray], epsilon: float = 1e-4) -> list[np.ndarray]:
    face_points = [point for point in brush_points if abs(float(np.dot(plane.normal, point)) - plane.distance) <= epsilon]
    if len(face_points) < 3:
        return []
    center = sum(face_points) / len(face_points)
    basis_u = _orthogonal_unit(plane.normal)
    basis_v = np.cross(plane.normal, basis_u)
    face_points.sort(key=lambda point: np.arctan2(np.dot(point - center, basis_v), np.dot(point - center, basis_u)))
    if np.dot(np.cross(face_points[1] - face_points[0], face_points[2] - face_points[0]), plane.normal) < 0.0:
        face_points.reverse()
    return face_points


def _orthogonal_unit(normal: np.ndarray) -> np.ndarray:
    if abs(float(normal[2])) < 0.9:
        candidate = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    else:
        candidate = np.array([0.0, 1.0, 0.0], dtype=np.float64)
    unit = np.cross(candidate, normal)
    return unit / np.linalg.norm(unit)


def _face_uv(face: BrushFace, vertex: np.ndarray) -> tuple[float, float]:
    if face.u_axis is None or face.v_axis is None:
        return (0.0, 0.0)
    u_axis = np.asarray(face.u_axis[:3], dtype=np.float64)
    v_axis = np.asarray(face.v_axis[:3], dtype=np.float64)
    scale_u = face.scale[0] if face.scale[0] != 0.0 else 1.0
    scale_v = face.scale[1] if face.scale[1] != 0.0 else 1.0
    u = (float(np.dot(vertex, u_axis)) + face.u_axis[3]) / scale_u
    v = (float(np.dot(vertex, v_axis)) + face.v_axis[3]) / scale_v
    return (u, v)