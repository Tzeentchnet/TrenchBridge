from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from trenchbridge.diagnostics import Diagnostic, error, warning


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class MccToolchainConfig:
    tool_exe: Path
    tags_dir: Path
    data_dir: Path
    maps_dir: Path | None = None
    launch_command: str | None = None


@dataclass(frozen=True)
class BspCompilerConfig:
    executable: Path | None = None
    format: str = "quake2"


@dataclass(frozen=True)
class BridgeConfig:
    name: str
    toolchain: MccToolchainConfig
    bsp: BspCompilerConfig = field(default_factory=BspCompilerConfig)
    material_map: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "BridgeConfig":
        if not path.exists():
            raise ConfigError(f"profile does not exist: {path}")
        with path.open("rb") as profile_file:
            raw = tomllib.load(profile_file)
        return cls.from_dict(raw, base_dir=path.parent)

    @classmethod
    def from_dict(cls, raw: dict[str, object], base_dir: Path | None = None) -> "BridgeConfig":
        try:
            name = str(raw.get("name", "mcc-h1"))
            toolchain_raw = _expect_table(raw, "toolchain")
            toolchain = MccToolchainConfig(
                tool_exe=_resolve_path(toolchain_raw["tool_exe"], base_dir),
                tags_dir=_resolve_path(toolchain_raw["tags_dir"], base_dir),
                data_dir=_resolve_path(toolchain_raw["data_dir"], base_dir),
                maps_dir=_resolve_optional_path(toolchain_raw.get("maps_dir"), base_dir),
                launch_command=_optional_string(toolchain_raw.get("launch_command")),
            )
            bsp_raw = raw.get("bsp", {})
            if not isinstance(bsp_raw, dict):
                raise ConfigError("bsp must be a TOML table")
            bsp = BspCompilerConfig(
                executable=_resolve_optional_path(bsp_raw.get("executable"), base_dir),
                format=str(bsp_raw.get("format", "quake2")),
            )
            material_map_raw = raw.get("materials", {})
            if not isinstance(material_map_raw, dict):
                raise ConfigError("materials must be a TOML table")
            material_map = {str(key).lower(): str(value) for key, value in material_map_raw.items()}
        except KeyError as exc:
            raise ConfigError(f"missing required profile key: {exc.args[0]}") from exc
        return cls(name=name, toolchain=toolchain, bsp=bsp, material_map=material_map)

    def validate_paths(self, require_existing: bool = True) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        required_paths = {
            "toolchain.tool_exe": self.toolchain.tool_exe,
            "toolchain.tags_dir": self.toolchain.tags_dir,
            "toolchain.data_dir": self.toolchain.data_dir,
        }
        optional_paths = {
            "toolchain.maps_dir": self.toolchain.maps_dir,
            "bsp.executable": self.bsp.executable,
        }

        for label, path in required_paths.items():
            if not path.exists():
                diagnostics.append(error(f"{label} does not exist: {path}") if require_existing else warning(f"{label} does not exist yet: {path}"))
        for label, path in optional_paths.items():
            if path is not None and not path.exists():
                diagnostics.append(error(f"{label} does not exist: {path}") if require_existing else warning(f"{label} does not exist yet: {path}"))
        if self.bsp.format not in {"quake", "quake2"}:
            diagnostics.append(error(f"unsupported BSP format: {self.bsp.format}"))
        return diagnostics


def _expect_table(raw: dict[str, object], key: str) -> dict[str, object]:
    value = raw.get(key)
    if not isinstance(value, dict):
        raise ConfigError(f"{key} must be a TOML table")
    return value


def _optional_string(value: object) -> str | None:
    return None if value is None else str(value)


def _resolve_optional_path(value: object, base_dir: Path | None) -> Path | None:
    return None if value in (None, "") else _resolve_path(value, base_dir)


def _resolve_path(value: object, base_dir: Path | None) -> Path:
    path = Path(str(value)).expanduser()
    if not path.is_absolute() and base_dir is not None:
        path = base_dir / path
    return path