from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from trenchbridge.config import BridgeConfig


@dataclass(frozen=True)
class ToolCommand:
    executable: Path
    args: tuple[str, ...]

    def as_list(self) -> list[str]:
        return [str(self.executable), *self.args]


def structure_command(config: BridgeConfig, scenario_structure_path: str) -> ToolCommand:
    return ToolCommand(config.toolchain.tool_exe, ("structure", scenario_structure_path))


def lightmaps_command(config: BridgeConfig, scenario_path: str, scenario_structure_path: str) -> ToolCommand:
    return ToolCommand(config.toolchain.tool_exe, ("lightmaps", scenario_path, scenario_structure_path, "0", "0.9"))


def build_cache_file_command(config: BridgeConfig, scenario_path: str) -> ToolCommand:
    return ToolCommand(config.toolchain.tool_exe, ("build-cache-file", scenario_path))