from __future__ import annotations

import json
from pathlib import Path

from trenchbridge.build import build_artifacts
from trenchbridge.cli import main
from trenchbridge.config import BridgeConfig
from trenchbridge.halo1.materials import PLACEHOLDER_SHADER_NOTE
from trenchbridge.trenchbroom.map_parser import parse_map, parse_map_file


def test_build_artifacts_writes_manifest_materials_and_entities(tmp_path: Path) -> None:
    map_file = parse_map_file(Path("examples/box.map"))
    config = BridgeConfig.load(Path("profiles/mcc-h1.example.toml"))

    result = build_artifacts(map_file, config, tmp_path)

    assert result.jms_path.exists()
    assert result.source_jms_path.exists()
    assert result.obj_path.exists()
    assert result.commands_path.exists()
    assert result.scenario_path.exists()
    assert result.source_scenario_path.exists()
    assert result.manifest_path.exists()
    assert result.materials_path.exists()
    assert len(result.source_material_paths) == 2
    assert all(path.exists() for path in result.source_material_paths)
    assert result.entities_path.exists()
    assert result.diagnostics == ()

    jms_text = result.jms_path.read_text(encoding="utf-8")
    assert "levels/trenchbridge/example/example\n<none>\n" in jms_text
    assert "levels/trenchbridge/example/metal\n<none>\n" in jms_text
    assert "\nexample\n<none>\n" not in jms_text
    assert "\nmetal\n<none>\n" not in jms_text
    assert result.source_jms_path.read_text(encoding="utf-8") == jms_text

    obj_text = result.obj_path.read_text(encoding="utf-8")
    assert obj_text.startswith("# TrenchBridge debug OBJ\n")
    assert obj_text.count("\nv ") == 24
    assert obj_text.count("\nf ") == 12
    assert "\nusemtl example\n" in obj_text
    assert "\nusemtl metal\n" in obj_text

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["counts"] == {"entities": 3, "brushes": 1, "faces": 6, "textures": 2}
    assert manifest["artifacts"]["jms"] == str(result.jms_path)
    assert manifest["artifacts"]["source_jms"] == str(result.source_jms_path)
    assert manifest["artifacts"]["obj"] == str(result.obj_path)
    assert manifest["artifacts"]["commands"] == str(result.commands_path)
    assert manifest["artifacts"]["scenario"] == str(result.scenario_path)
    assert manifest["artifacts"]["source_scenario"] == str(result.source_scenario_path)
    assert manifest["source_materials"] == [str(path) for path in result.source_material_paths]
    assert manifest["diagnostics"] == []
    assert manifest["artifact_details"]["jms"]["exists"] is True
    assert manifest["artifact_details"]["jms"]["bytes"] > 0
    assert manifest["artifact_details"]["commands"]["exists"] is True
    assert manifest["artifact_details"]["commands"]["bytes"] > 0

    scenario = json.loads(result.scenario_path.read_text(encoding="utf-8"))
    assert json.loads(result.source_scenario_path.read_text(encoding="utf-8")) == scenario
    assert scenario == {
        "name": "box",
        "structure_bsp": "levels/trenchbridge/box/box",
        "player_starts": [
            {"position": [0.0, 0.0, 0.0], "yaw_degrees": 90.0, "source_index": 1}
        ],
        "lights": [
            {"position": [0.0, 1.5, 0.0], "intensity": 300.0, "source_index": 2}
        ],
        "ignored_entities": [],
    }

    commands = json.loads(result.commands_path.read_text(encoding="utf-8"))
    assert [command["name"] for command in commands] == ["structure", "lightmaps", "build-cache-file"]
    assert commands[0]["command"] == [str(config.toolchain.tool_exe), "structure", "levels/trenchbridge/box/box"]
    assert commands[0]["inputs"] == {
        "jms": str(result.source_jms_path),
        "scenario_stub": str(result.source_scenario_path),
        "scenario_structure": "levels/trenchbridge/box/box",
    }
    assert commands[1]["command"] == [
        str(config.toolchain.tool_exe),
        "lightmaps",
        "levels/trenchbridge/box/box",
        "levels/trenchbridge/box/box",
        "0",
        "0.9",
    ]
    assert commands[1]["depends_on"] == ["structure"]
    assert commands[2]["command"] == [str(config.toolchain.tool_exe), "build-cache-file", "levels/trenchbridge/box/box"]
    assert commands[2]["depends_on"] == ["lightmaps"]

    materials = json.loads(result.materials_path.read_text(encoding="utf-8"))
    assert materials == [
        {"texture": "example", "shader_path": "levels/trenchbridge/example/example", "mapped": True},
        {"texture": "metal", "shader_path": "levels/trenchbridge/example/metal", "mapped": True},
    ]
    source_materials = [json.loads(path.read_text(encoding="utf-8")) for path in result.source_material_paths]
    assert source_materials == [
        {
            "texture": "example",
            "shader_path": "levels/trenchbridge/example/example",
            "placeholder": True,
            "notes": PLACEHOLDER_SHADER_NOTE,
        },
        {
            "texture": "metal",
            "shader_path": "levels/trenchbridge/example/metal",
            "placeholder": True,
            "notes": PLACEHOLDER_SHADER_NOTE,
        },
    ]

    entities = json.loads(result.entities_path.read_text(encoding="utf-8"))
    assert [entity["classname"] for entity in entities] == ["info_player_start", "light"]
    assert [entity["kind"] for entity in entities] == ["player_start", "light"]
    assert entities[0]["yaw_degrees"] == 90.0
    assert entities[1]["halo_origin"] == [0.0, 1.5, 0.0]
    assert entities[1]["intensity"] == 300.0


def test_build_artifacts_warns_for_unsupported_entities(tmp_path: Path) -> None:
    map_file = parse_map(
        Path("examples/box.map").read_text(encoding="utf-8")
        + """
        {
        "classname" "monster_grunt"
        "origin" "0 0 8"
        }
        """
    )
    config = BridgeConfig.load(Path("profiles/mcc-h1.example.toml"))

    result = build_artifacts(map_file, config, tmp_path)

    assert [diagnostic.message for diagnostic in result.diagnostics] == ["unsupported entity ignored: monster_grunt at index 3"]
    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["diagnostics"] == [
        {"level": "warning", "message": "unsupported entity ignored: monster_grunt at index 3"}
    ]
    entities = json.loads(result.entities_path.read_text(encoding="utf-8"))
    assert entities[2]["kind"] == "unsupported"
    assert entities[2]["halo_origin"] == [0.0, 0.25, 0.0]
    scenario = json.loads(result.scenario_path.read_text(encoding="utf-8"))
    assert scenario["ignored_entities"] == [{"classname": "monster_grunt", "source_index": 3}]


def test_build_cli_writes_default_artifacts(tmp_path: Path, monkeypatch) -> None:
    map_path = Path("examples/box.map").resolve()
    profile_path = Path("profiles/mcc-h1.example.toml").resolve()
    monkeypatch.chdir(tmp_path)

    exit_code = main(
        [
            "build",
            str(map_path),
            "--profile",
            str(profile_path),
            "--allow-missing-tools",
            "--no-launch",
        ]
    )

    assert exit_code == 0
    assert (tmp_path / "build" / "box" / "box.jms").exists()
    assert (tmp_path / "build" / "box" / "data" / "levels" / "trenchbridge" / "box" / "box.jms").exists()
    assert (tmp_path / "build" / "box" / "debug.obj").exists()
    assert (tmp_path / "build" / "box" / "commands.json").exists()
    assert (tmp_path / "build" / "box" / "scenario.json").exists()
    assert (tmp_path / "build" / "box" / "data" / "levels" / "trenchbridge" / "box" / "scenario.json").exists()
    assert (tmp_path / "build" / "box" / "data" / "levels" / "trenchbridge" / "example" / "example.shader.json").exists()
    assert (tmp_path / "build" / "box" / "data" / "levels" / "trenchbridge" / "example" / "metal.shader.json").exists()
    assert (tmp_path / "build" / "box" / "manifest.json").exists()