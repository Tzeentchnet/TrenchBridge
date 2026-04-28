from __future__ import annotations

from pathlib import Path

from trenchbridge.config import BridgeConfig


def test_config_loads_example_with_relaxed_path_validation() -> None:
    config = BridgeConfig.load(Path("profiles/mcc-h1.example.toml"))

    diagnostics = config.validate_paths(require_existing=False)

    assert config.name == "mcc-h1"
    assert config.bsp.format == "quake2"
    assert config.material_map["example"] == "levels/trenchbridge/example/example"
    assert all(diagnostic.level in {"warning", "error"} for diagnostic in diagnostics)