from __future__ import annotations

from pathlib import Path

import numpy as np

from trenchbridge.halo1.jms import write_jms, write_world_jms
from trenchbridge.mesh.model import make_box_mesh
from trenchbridge.mesh.transforms import default_trenchbroom_to_halo
from trenchbridge.trenchbroom.map_parser import parse_map_file


def test_default_axis_transform_swaps_y_and_z_with_scale() -> None:
    transform = default_trenchbroom_to_halo(scale=0.5)
    points = np.array([[2.0, 4.0, 8.0]], dtype=np.float64)

    transformed = transform.apply_points(points)

    np.testing.assert_allclose(transformed, [[1.0, 4.0, 2.0]])


def test_write_jms_contains_expected_sections(tmp_path: Path) -> None:
    output = tmp_path / "box.jms"
    write_jms(make_box_mesh(material_name="example"), output)

    text = output.read_text(encoding="utf-8")

    assert text.startswith("8200\n")
    assert "example\n<none>\n" in text
    assert "unnamed\n8\n" in text
    assert text.strip().endswith("0 0 3 4 7")


def test_write_world_jms_uses_map_brush_materials(tmp_path: Path) -> None:
    output = tmp_path / "box.jms"
    map_file = parse_map_file(Path("examples/box.map"))

    write_world_jms(map_file, output)

    text = output.read_text(encoding="utf-8")
    assert "example\n<none>\n" in text
    assert "metal\n<none>\n" in text
    assert "unnamed\n24\n" in text