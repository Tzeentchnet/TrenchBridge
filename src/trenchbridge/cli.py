from __future__ import annotations

import argparse
import json
from pathlib import Path

from trenchbridge.build import build_artifacts
from trenchbridge.config import BridgeConfig, ConfigError
from trenchbridge.halo1.execution import run_command_plan
from trenchbridge.halo1.install import install_source_tree
from trenchbridge.halo1.jms import write_world_jms
from trenchbridge.trenchbroom.map_parser import MapParseError, parse_map_file


def _add_map_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("map", type=Path, help="Path to a TrenchBroom .map file")


def cmd_inspect(args: argparse.Namespace) -> int:
    map_file = parse_map_file(args.map)
    summary = {
        "path": str(args.map),
        "entities": len(map_file.entities),
        "brushes": sum(len(entity.brushes) for entity in map_file.entities),
        "faces": sum(len(brush.faces) for entity in map_file.entities for brush in entity.brushes),
        "class_names": sorted({entity.classname for entity in map_file.entities if entity.classname}),
        "textures": sorted(map_file.textures),
    }
    print(json.dumps(summary, indent=2))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    map_file = parse_map_file(args.map)
    config = BridgeConfig.load(args.profile)
    diagnostics = config.validate_paths(require_existing=not args.allow_missing_tools)
    diagnostics.extend(map_file.validate())

    for diagnostic in diagnostics:
        print(f"{diagnostic.level}: {diagnostic.message}")

    errors = [diagnostic for diagnostic in diagnostics if diagnostic.level == "error"]
    if errors:
        return 1

    print(
        f"ok: {args.map} has {len(map_file.entities)} entities, "
        f"{sum(len(entity.brushes) for entity in map_file.entities)} brushes"
    )
    return 0


def cmd_export_jms(args: argparse.Namespace) -> int:
    map_file = parse_map_file(args.map)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    write_world_jms(map_file, args.output)
    print(f"wrote: {args.output}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    map_file = parse_map_file(args.map)
    config = BridgeConfig.load(args.profile)
    diagnostics = config.validate_paths(require_existing=not args.allow_missing_tools)
    diagnostics.extend(map_file.validate())
    output_dir = args.output_dir or Path("build") / args.map.stem

    errors = [diagnostic for diagnostic in diagnostics if diagnostic.level == "error"]
    if errors:
        for diagnostic in diagnostics:
            print(f"{diagnostic.level}: {diagnostic.message}")
        return 1

    result = build_artifacts(map_file, config, output_dir)
    diagnostics.extend(result.diagnostics)
    for diagnostic in diagnostics:
        print(f"{diagnostic.level}: {diagnostic.message}")

    print(f"wrote: {result.jms_path}")
    print(f"wrote: {result.source_jms_path}")
    print(f"wrote: {result.obj_path}")
    print(f"wrote: {result.commands_path}")
    print(f"wrote: {result.scenario_path}")
    print(f"wrote: {result.source_scenario_path}")
    for source_material_path in result.source_material_paths:
        print(f"wrote: {source_material_path}")
    print(f"wrote: {result.manifest_path}")
    return 0


def cmd_run_plan(args: argparse.Namespace) -> int:
    execution = run_command_plan(args.plan, execute=args.execute, include_launch=args.include_launch)
    for step in execution["steps"]:
        print(f"{step['status']}: {step['name']} -> {step['log']}")
    print(f"wrote: {args.plan.parent / 'execution.json'}")
    return 0 if execution["status"] == "ok" else 1


def cmd_install_source(args: argparse.Namespace) -> int:
    config = BridgeConfig.load(args.profile)
    result = install_source_tree(args.build_dir, config.toolchain.data_dir, execute=args.execute)
    for installed_file in result["files"]:
        action = "copied" if installed_file["copied"] else "would copy"
        print(f"{action}: {installed_file['source']} -> {installed_file['destination']}")
    print(f"wrote: {args.build_dir / 'install.json'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="trenchbridge")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="Summarize a TrenchBroom .map file")
    _add_map_argument(inspect_parser)
    inspect_parser.set_defaults(func=cmd_inspect)

    validate_parser = subparsers.add_parser("validate", help="Validate map and MCC profile inputs")
    _add_map_argument(validate_parser)
    validate_parser.add_argument("--profile", type=Path, required=True, help="Path to a TrenchBridge profile TOML file")
    validate_parser.add_argument(
        "--allow-missing-tools",
        action="store_true",
        help="Treat missing external tool paths as warnings for local development",
    )
    validate_parser.set_defaults(func=cmd_validate)

    export_parser = subparsers.add_parser("export-jms", help="Export an initial Halo JMS artifact")
    _add_map_argument(export_parser)
    export_parser.add_argument("output", type=Path, help="Destination .jms path")
    export_parser.set_defaults(func=cmd_export_jms)

    build_command = subparsers.add_parser("build", help="Prepare local Halo-facing build artifacts")
    _add_map_argument(build_command)
    build_command.add_argument("--profile", type=Path, required=True, help="Path to a TrenchBridge profile TOML file")
    build_command.add_argument("--output-dir", type=Path, help="Destination artifact directory, defaults to build/<map name>")
    build_command.add_argument(
        "--allow-missing-tools",
        action="store_true",
        help="Treat missing external tool paths as warnings for local development",
    )
    build_command.add_argument(
        "--no-launch",
        action="store_true",
        help="Prepare artifacts without launching MCC after build orchestration is available",
    )
    build_command.set_defaults(func=cmd_build)

    run_plan_command = subparsers.add_parser("run-plan", help="Dry-run or execute a generated command plan")
    run_plan_command.add_argument("plan", type=Path, help="Path to commands.json")
    run_plan_command.add_argument("--execute", action="store_true", help="Actually run command steps; defaults to dry-run")
    run_plan_command.add_argument("--include-launch", action="store_true", help="Include launch steps when present")
    run_plan_command.set_defaults(func=cmd_run_plan)

    install_source_command = subparsers.add_parser("install-source", help="Copy generated build data into a profile data_dir")
    install_source_command.add_argument("build_dir", type=Path, help="Build artifact directory containing a data/ source tree")
    install_source_command.add_argument("--profile", type=Path, required=True, help="Path to a TrenchBridge profile TOML file")
    install_source_command.add_argument("--execute", action="store_true", help="Actually copy files; defaults to dry-run")
    install_source_command.set_defaults(func=cmd_install_source)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, MapParseError, OSError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())