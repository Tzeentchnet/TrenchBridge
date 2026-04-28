from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from trenchbridge.config import BridgeConfig
from trenchbridge.diagnostics import Diagnostic, warning
from trenchbridge.halo1.jms import write_world_jms
from trenchbridge.halo1.materials import write_placeholder_shader_sources
from trenchbridge.halo1.scenario import write_scenario_stub
from trenchbridge.halo1.toolchain import build_cache_file_command, lightmaps_command, structure_command
from trenchbridge.mesh.brush import build_world_mesh
from trenchbridge.mesh.obj import write_obj
from trenchbridge.mesh.transforms import default_trenchbroom_to_halo
from trenchbridge.trenchbroom.map_parser import Entity, MapFile


SUPPORTED_ENTITY_CLASSES = frozenset({"info_player_start", "light"})


@dataclass(frozen=True)
class BuildResult:
    output_dir: Path
    jms_path: Path
    source_jms_path: Path
    obj_path: Path
    commands_path: Path
    scenario_path: Path
    source_scenario_path: Path
    manifest_path: Path
    materials_path: Path
    source_material_paths: tuple[Path, ...]
    entities_path: Path
    diagnostics: tuple[Diagnostic, ...]


def build_artifacts(map_file: MapFile, config: BridgeConfig, output_dir: Path) -> BuildResult:
    output_dir.mkdir(parents=True, exist_ok=True)

    map_name = _map_stem(map_file)
    source_dir = output_dir / "data" / "levels" / "trenchbridge" / map_name
    source_dir.mkdir(parents=True, exist_ok=True)

    jms_path = output_dir / f"{map_name}.jms"
    source_jms_path = source_dir / f"{map_name}.jms"
    obj_path = output_dir / "debug.obj"
    commands_path = output_dir / "commands.json"
    scenario_path = output_dir / "scenario.json"
    source_scenario_path = source_dir / "scenario.json"
    materials_path = output_dir / "materials.json"
    entities_path = output_dir / "entities.json"
    manifest_path = output_dir / "manifest.json"

    write_world_jms(map_file, jms_path, material_map=config.material_map)
    write_world_jms(map_file, source_jms_path, material_map=config.material_map)
    write_obj(build_world_mesh(map_file), obj_path)

    materials, diagnostics = _material_report(map_file, config)
    entities, entity_diagnostics = _entity_report(map_file)
    commands = _command_plan(map_file, config, source_jms_path, source_scenario_path)
    diagnostics.extend(entity_diagnostics)

    write_scenario_stub(map_name, entities, scenario_path)
    write_scenario_stub(map_name, entities, source_scenario_path)
    source_material_paths = write_placeholder_shader_sources(output_dir, materials)
    _write_json(commands_path, commands)
    _write_json(materials_path, materials)
    _write_json(entities_path, entities)

    manifest = _manifest(
        map_file,
        config,
        jms_path,
        source_jms_path,
        obj_path,
        commands_path,
        scenario_path,
        source_scenario_path,
        materials_path,
        source_material_paths,
        entities_path,
        materials,
        entities,
        diagnostics,
    )
    _write_json(manifest_path, manifest)

    return BuildResult(
        output_dir=output_dir,
        jms_path=jms_path,
        source_jms_path=source_jms_path,
        obj_path=obj_path,
        commands_path=commands_path,
        scenario_path=scenario_path,
        source_scenario_path=source_scenario_path,
        manifest_path=manifest_path,
        materials_path=materials_path,
        source_material_paths=tuple(source_material_paths),
        entities_path=entities_path,
        diagnostics=tuple(diagnostics),
    )


def _map_stem(map_file: MapFile) -> str:
    if map_file.path is None:
        return "world"
    return map_file.path.stem


def _material_report(map_file: MapFile, config: BridgeConfig) -> tuple[list[dict[str, object]], list[Diagnostic]]:
    diagnostics: list[Diagnostic] = []
    materials: list[dict[str, object]] = []
    for texture in sorted(map_file.textures):
        shader_path = config.material_map.get(texture.lower())
        if shader_path is None:
            diagnostics.append(warning(f"no material mapping for texture: {texture}"))
        materials.append(
            {
                "texture": texture,
                "shader_path": shader_path,
                "mapped": shader_path is not None,
            }
        )
    return materials, diagnostics


def _entity_report(map_file: MapFile) -> tuple[list[dict[str, object]], list[Diagnostic]]:
    transform = default_trenchbroom_to_halo()
    entities: list[dict[str, object]] = []
    diagnostics: list[Diagnostic] = []
    for index, entity in enumerate(map_file.entities):
        if entity.classname == "worldspawn":
            continue
        origin = _parse_origin(entity)
        translated_origin = None
        if origin is not None:
            translated_origin = transform.apply_points(np.asarray([origin], dtype=np.float64))[0].tolist()
        record: dict[str, object] = {
            "index": index,
            "classname": entity.classname,
            "kind": _entity_kind(entity),
            "origin": origin,
            "halo_origin": translated_origin,
            "properties": dict(sorted(entity.properties.items())),
        }
        if entity.classname == "info_player_start":
            record["yaw_degrees"] = _parse_float_property(entity, "angle", default=0.0)
        elif entity.classname == "light":
            record["intensity"] = _parse_float_property(entity, "light", default=300.0)
        elif entity.classname not in SUPPORTED_ENTITY_CLASSES:
            diagnostics.append(warning(f"unsupported entity ignored: {entity.classname or '<missing classname>'} at index {index}"))
        entities.append(record)
    return entities, diagnostics


def _entity_kind(entity: Entity) -> str:
    if entity.classname == "info_player_start":
        return "player_start"
    if entity.classname == "light":
        return "light"
    return "unsupported"


def _parse_origin(entity: Entity) -> list[float] | None:
    raw_origin = entity.properties.get("origin")
    if raw_origin is None:
        return None
    parts = raw_origin.split()
    if len(parts) != 3:
        return None
    try:
        return [float(part) for part in parts]
    except ValueError:
        return None


def _parse_float_property(entity: Entity, key: str, default: float) -> float:
    value = entity.properties.get(key)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def _command_plan(map_file: MapFile, config: BridgeConfig, source_jms_path: Path, source_scenario_path: Path) -> list[dict[str, object]]:
    map_name = _map_stem(map_file)
    scenario_path = f"levels/trenchbridge/{map_name}/{map_name}"
    scenario_structure_path = scenario_path
    structure = structure_command(config, scenario_structure_path)
    lightmaps = lightmaps_command(config, scenario_path, scenario_structure_path)
    cache = build_cache_file_command(config, scenario_path)
    commands: list[dict[str, object]] = [
        {
            "name": "structure",
            "description": "Compile the generated JMS into a Halo 1 structure BSP.",
            "working_directory": str(config.toolchain.data_dir),
            "executable": str(structure.executable),
            "args": list(structure.args),
            "command": structure.as_list(),
            "inputs": {
                "jms": str(source_jms_path),
                "scenario_stub": str(source_scenario_path),
                "scenario_structure": scenario_structure_path,
            },
        },
        {
            "name": "lightmaps",
            "description": "Generate Halo 1 lightmaps for the compiled structure BSP.",
            "working_directory": str(config.toolchain.data_dir),
            "executable": str(lightmaps.executable),
            "args": list(lightmaps.args),
            "command": lightmaps.as_list(),
            "depends_on": ["structure"],
            "inputs": {
                "scenario": scenario_path,
                "scenario_structure": scenario_structure_path,
            },
        },
        {
            "name": "build-cache-file",
            "description": "Build an MCC-loadable cache file for the generated scenario.",
            "working_directory": str(config.toolchain.data_dir),
            "executable": str(cache.executable),
            "args": list(cache.args),
            "command": cache.as_list(),
            "depends_on": ["lightmaps"],
            "inputs": {
                "scenario": scenario_path,
            },
        },
    ]
    if config.toolchain.launch_command:
        commands.append(
            {
                "name": "launch",
                "description": "Launch MCC using the configured profile command.",
                "working_directory": str(config.toolchain.maps_dir or config.toolchain.data_dir),
                "shell": config.toolchain.launch_command,
                "depends_on": ["build-cache-file"],
            }
        )
    return commands


def _manifest(
    map_file: MapFile,
    config: BridgeConfig,
    jms_path: Path,
    source_jms_path: Path,
    obj_path: Path,
    commands_path: Path,
    scenario_path: Path,
    source_scenario_path: Path,
    materials_path: Path,
    source_material_paths: list[Path],
    entities_path: Path,
    materials: list[dict[str, object]],
    entities: list[dict[str, object]],
    diagnostics: list[Diagnostic],
) -> dict[str, object]:
    brush_count = sum(len(entity.brushes) for entity in map_file.entities)
    face_count = sum(len(brush.faces) for entity in map_file.entities for brush in entity.brushes)
    artifacts = {
        "jms": str(jms_path),
        "source_jms": str(source_jms_path),
        "obj": str(obj_path),
        "commands": str(commands_path),
        "scenario": str(scenario_path),
        "source_scenario": str(source_scenario_path),
        "materials": str(materials_path),
        "entities": str(entities_path),
    }
    source_materials = {f"source_material_{index}": str(path) for index, path in enumerate(source_material_paths)}
    artifacts.update(source_materials)
    return {
        "map": str(map_file.path) if map_file.path is not None else None,
        "profile": config.name,
        "counts": {
            "entities": len(map_file.entities),
            "brushes": brush_count,
            "faces": face_count,
            "textures": len(map_file.textures),
        },
        "artifacts": artifacts,
        "artifact_details": _artifact_details(artifacts),
        "source_materials": [str(path) for path in source_material_paths],
        "diagnostics": [diagnostic.__dict__ for diagnostic in diagnostics],
        "materials": materials,
        "entities": entities,
    }


def _artifact_details(artifacts: dict[str, str]) -> dict[str, dict[str, object]]:
    details: dict[str, dict[str, object]] = {}
    for label, artifact in artifacts.items():
        path = Path(artifact)
        details[label] = {
            "path": artifact,
            "exists": path.exists(),
            "bytes": path.stat().st_size if path.exists() else 0,
        }
    return details


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")