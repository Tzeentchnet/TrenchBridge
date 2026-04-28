from __future__ import annotations

import json
from pathlib import Path


PLACEHOLDER_SHADER_NOTE = "Placeholder shader source for build diagnostics; real MCC shader generation is not implemented yet."


def write_placeholder_shader_sources(output_dir: Path, materials: list[dict[str, object]]) -> list[Path]:
    paths: list[Path] = []
    for material in materials:
        shader_path = material.get("shader_path")
        if not isinstance(shader_path, str) or not shader_path:
            continue
        source_path = output_dir / "data" / Path(*shader_path.split("/")).with_suffix(".shader.json")
        source_path.parent.mkdir(parents=True, exist_ok=True)
        payload = placeholder_shader_payload(material["texture"], shader_path)
        source_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        paths.append(source_path)
    return paths


def placeholder_shader_payload(texture: object, shader_path: str) -> dict[str, object]:
    return {
        "texture": texture,
        "shader_path": shader_path,
        "placeholder": True,
        "notes": PLACEHOLDER_SHADER_NOTE,
    }