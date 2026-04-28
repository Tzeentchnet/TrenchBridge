from __future__ import annotations

import json
from pathlib import Path


def write_scenario_stub(map_name: str, entities: list[dict[str, object]], path: Path) -> dict[str, object]:
    scenario = make_scenario_stub(map_name, entities)
    path.write_text(json.dumps(scenario, indent=2) + "\n", encoding="utf-8")
    return scenario


def make_scenario_stub(map_name: str, entities: list[dict[str, object]]) -> dict[str, object]:
    player_starts: list[dict[str, object]] = []
    lights: list[dict[str, object]] = []
    ignored: list[dict[str, object]] = []

    for entity in entities:
        kind = entity.get("kind")
        if kind == "player_start":
            player_starts.append(
                {
                    "position": entity.get("halo_origin"),
                    "yaw_degrees": entity.get("yaw_degrees", 0.0),
                    "source_index": entity.get("index"),
                }
            )
        elif kind == "light":
            lights.append(
                {
                    "position": entity.get("halo_origin"),
                    "intensity": entity.get("intensity", 300.0),
                    "source_index": entity.get("index"),
                }
            )
        else:
            ignored.append(
                {
                    "classname": entity.get("classname"),
                    "source_index": entity.get("index"),
                }
            )

    return {
        "name": map_name,
        "structure_bsp": f"levels/trenchbridge/{map_name}/{map_name}",
        "player_starts": player_starts,
        "lights": lights,
        "ignored_entities": ignored,
    }