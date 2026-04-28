from __future__ import annotations

from pathlib import Path

from trenchbridge.trenchbroom.map_parser import parse_map, parse_map_file


def test_parse_fixture_map() -> None:
    map_file = parse_map_file(Path("examples/box.map"))

    assert len(map_file.entities) == 3
    assert map_file.entities[0].classname == "worldspawn"
    assert len(map_file.entities[0].brushes) == 1
    assert len(map_file.entities[0].brushes[0].faces) == 6
    assert map_file.textures == {"example", "metal"}


def test_parse_classic_quake_texture_parameters() -> None:
    map_file = parse_map(
        """
        {
        "classname" "worldspawn"
        {
        ( 0 0 0 ) ( 1 0 0 ) ( 1 1 0 ) example 16 32 0 0.5 0.5
        ( 0 0 1 ) ( 1 0 1 ) ( 1 1 1 ) example 0 0 0 1 1
        ( 0 0 0 ) ( 0 0 1 ) ( 1 0 1 ) example 0 0 0 1 1
        ( 1 0 0 ) ( 1 0 1 ) ( 1 1 1 ) example 0 0 0 1 1
        }
        }
        """
    )

    first_face = map_file.entities[0].brushes[0].faces[0]
    assert first_face.u_axis == (1.0, 0.0, 0.0, 16.0)
    assert first_face.v_axis == (0.0, -1.0, 0.0, 32.0)
    assert first_face.scale == (0.5, 0.5)