from __future__ import annotations

from pathlib import Path

from trenchbridge.config import BridgeConfig
from trenchbridge.halo1.toolchain import build_cache_file_command, lightmaps_command, structure_command


def test_halo1_toolchain_commands_use_profile_tool_exe() -> None:
    config = BridgeConfig.load(Path("profiles/mcc-h1.example.toml"))

    structure = structure_command(config, "levels/trenchbridge/box/box")
    lightmaps = lightmaps_command(config, "levels/trenchbridge/box/box", "levels/trenchbridge/box/box")
    cache = build_cache_file_command(config, "levels/trenchbridge/box/box")

    assert structure.as_list() == [str(config.toolchain.tool_exe), "structure", "levels/trenchbridge/box/box"]
    assert lightmaps.as_list() == [
        str(config.toolchain.tool_exe),
        "lightmaps",
        "levels/trenchbridge/box/box",
        "levels/trenchbridge/box/box",
        "0",
        "0.9",
    ]
    assert cache.as_list() == [str(config.toolchain.tool_exe), "build-cache-file", "levels/trenchbridge/box/box"]