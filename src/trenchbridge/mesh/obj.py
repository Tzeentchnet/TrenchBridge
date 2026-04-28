from __future__ import annotations

from pathlib import Path

from trenchbridge.mesh.model import Mesh
from trenchbridge.mesh.transforms import default_trenchbroom_to_halo


def write_obj(mesh: Mesh, path: Path) -> None:
    transform = default_trenchbroom_to_halo()
    vertices = transform.apply_points(mesh.vertices)
    normals = transform.apply_normals(mesh.normals)

    lines: list[str] = ["# TrenchBridge debug OBJ"]
    for vertex in vertices:
        lines.append(f"v {vertex[0]:.6f} {vertex[1]:.6f} {vertex[2]:.6f}")
    for uv in mesh.uvs:
        lines.append(f"vt {uv[0]:.6f} {1.0 - uv[1]:.6f}")
    for normal in normals:
        lines.append(f"vn {normal[0]:.6f} {normal[1]:.6f} {normal[2]:.6f}")

    current_material = None
    for triangle, material_index in zip(mesh.indices, mesh.material_indices, strict=True):
        material = mesh.materials[int(material_index)].name
        if material != current_material:
            lines.append(f"usemtl {material}")
            current_material = material
        a, b, c = (int(index) + 1 for index in triangle)
        lines.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")