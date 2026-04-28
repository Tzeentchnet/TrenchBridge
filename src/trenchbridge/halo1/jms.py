from __future__ import annotations

from pathlib import Path
from typing import Mapping

from trenchbridge.mesh.brush import build_world_mesh
from trenchbridge.mesh.model import MaterialSlot, Mesh
from trenchbridge.mesh.transforms import default_trenchbroom_to_halo
from trenchbridge.trenchbroom.map_parser import MapFile


def write_world_jms(map_file: MapFile, path: Path, material_map: Mapping[str, str] | None = None) -> None:
    mesh = build_world_mesh(map_file)
    if material_map:
        mesh = _with_material_mappings(mesh, material_map)
    write_jms(mesh, path)


def write_placeholder_world_jms(map_file: MapFile, path: Path) -> None:
    write_world_jms(map_file, path)


def _with_material_mappings(mesh: Mesh, material_map: Mapping[str, str]) -> Mesh:
    materials = tuple(
        MaterialSlot(material.name, shader_path=material_map.get(material.name.lower()))
        for material in mesh.materials
    )
    return Mesh(
        vertices=mesh.vertices,
        normals=mesh.normals,
        uvs=mesh.uvs,
        indices=mesh.indices,
        material_indices=mesh.material_indices,
        materials=materials,
    )


def write_jms(mesh: Mesh, path: Path) -> None:
    transform = default_trenchbroom_to_halo()
    vertices = transform.apply_points(mesh.vertices)
    normals = transform.apply_normals(mesh.normals)

    lines: list[str] = []
    lines.append("8200")
    lines.append("1")
    lines.append("frame")
    lines.append("-1")
    lines.append("0 0 0")
    lines.append("1 0 0 0")
    lines.append(str(len(mesh.materials)))
    for material in mesh.materials:
        lines.append(material.shader_path or material.name)
        lines.append("<none>")
    lines.append("0")
    lines.append("1")
    lines.append("unnamed")
    lines.append(str(vertices.shape[0]))
    for vertex, normal, uv in zip(vertices, normals, mesh.uvs, strict=True):
        lines.append("0")
        lines.append(f"{vertex[0]:.6f} {vertex[1]:.6f} {vertex[2]:.6f}")
        lines.append(f"{normal[0]:.6f} {normal[1]:.6f} {normal[2]:.6f}")
        lines.append("-1")
        lines.append("0")
        lines.append(f"{uv[0]:.6f} {uv[1]:.6f}")
    lines.append(str(mesh.triangle_count))
    for triangle, material_index in zip(mesh.indices, mesh.material_indices, strict=True):
        lines.append(f"0 {int(material_index)} {int(triangle[0])} {int(triangle[1])} {int(triangle[2])}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")