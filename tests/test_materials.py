from __future__ import annotations

import json

from trenchbridge.halo1.materials import PLACEHOLDER_SHADER_NOTE, write_placeholder_shader_sources


def test_write_placeholder_shader_sources_skips_unmapped_materials(tmp_path) -> None:
    paths = write_placeholder_shader_sources(
        tmp_path,
        [
            {"texture": "example", "shader_path": "levels/trenchbridge/example/example", "mapped": True},
            {"texture": "missing", "shader_path": None, "mapped": False},
        ],
    )

    assert paths == [tmp_path / "data" / "levels" / "trenchbridge" / "example" / "example.shader.json"]
    assert json.loads(paths[0].read_text(encoding="utf-8")) == {
        "texture": "example",
        "shader_path": "levels/trenchbridge/example/example",
        "placeholder": True,
        "notes": PLACEHOLDER_SHADER_NOTE,
    }