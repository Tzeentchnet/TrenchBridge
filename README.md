# TrenchBridge

TrenchBridge is an early Python prototype for converting TrenchBroom maps into assets that can be compiled with the Halo 1 MCC mod tools.

The first milestone is intentionally small: parse TrenchBroom `.map` files, preserve geometry/material/entity data, validate an MCC profile, and establish export contracts for Halo-facing artifacts. Full BSP compilation and MCC `tool` orchestration will build on this scaffold.

## Current Commands

```powershell
trenchbridge validate examples/box.map --profile profiles/mcc-h1.example.toml
trenchbridge inspect examples/box.map
trenchbridge export-jms examples/box.map build/box.jms
trenchbridge build examples/box.map --profile profiles/mcc-h1.example.toml --allow-missing-tools --no-launch
trenchbridge install-source build/box --profile profiles/mcc-h1.example.toml
trenchbridge run-plan build/box/commands.json
```

`export-jms` currently triangulates convex brush geometry directly from `.map` plane definitions. A Quake BSP intermediate remains planned for production-grade CSG, T-junction handling, and compiler parity.

`build` prepares local Halo-facing artifacts under `build/<map name>` by default: a JMS file using profile shader mappings, a debug OBJ, a scenario stub, placeholder shader source files, a JSON manifest, a command plan, a material mapping report, and an entity translation report. It validates the configured MCC paths before writing artifacts; use `--allow-missing-tools` for local development without MCC installed.

The generated JMS, scenario stub, and placeholder shader source files are also mirrored into `build/<map name>/data/` to match the MCC source layout that `tool.exe` expects.

The command plan records the intended MCC stages without executing them yet: `tool structure`, `tool lightmaps`, `tool build-cache-file`, and an optional launch command when one is configured in the profile.

`run-plan` dry-runs a generated command plan by default and writes `execution.json` plus per-step logs under `logs/`. Pass `--execute` to run tool commands for a local MCC integration test, and `--include-launch` to include a configured launch step.

`install-source` dry-runs copying `build/<map name>/data/` into the configured MCC `data_dir`. Pass `--execute` only when the profile paths point at the intended MCC install.

The first full local map test sequence is: build with a local profile, inspect `manifest.json`, dry-run `install-source`, run `install-source --execute`, dry-run `run-plan`, then run `run-plan --execute` and inspect `execution.json` plus the generated logs.

The manifest records map counts, artifact paths, artifact existence/byte sizes, diagnostics, material mappings, and translated entity records so a build can be inspected without rerunning the exporter.

## Brief Tutorial: TrenchBroom Map To Halo MCC

1. Create or export a Quake/Valve 220 `.map` from TrenchBroom. For a first test, use a sealed convex room with simple textures plus an `info_player_start` and a `light` entity. The included smoke-test map is `examples/box.map`.

2. Copy the example profile and edit the MCC paths for your machine:

```powershell
Copy-Item profiles/mcc-h1.example.toml profiles/mcc-h1.local.toml
```

Update `tool_exe`, `data_dir`, `tags_dir`, and `maps_dir` in `profiles/mcc-h1.local.toml`. Add texture-to-shader mappings under `[materials]`, using TrenchBroom texture names on the left and Halo shader tag paths on the right.

3. Validate the map and profile:

```powershell
trenchbridge validate examples/box.map --profile profiles/mcc-h1.local.toml
```

During early setup, use `--allow-missing-tools` if you only want to inspect map parsing and artifacts before pointing at a real MCC install.

4. Build the local export package:

```powershell
trenchbridge build examples/box.map --profile profiles/mcc-h1.local.toml --no-launch
```

Inspect `build/box/manifest.json`, `build/box/debug.obj`, `build/box/materials.json`, and `build/box/entities.json`. The generated Halo-facing source mirror is under `build/box/data/`.

5. Dry-run the source install, then copy into MCC only after the destination paths look correct:

```powershell
trenchbridge install-source build/box --profile profiles/mcc-h1.local.toml
trenchbridge install-source build/box --profile profiles/mcc-h1.local.toml --execute
```

6. Dry-run the MCC command plan, then execute it when `commands.json` points at the expected tools and source paths:

```powershell
trenchbridge run-plan build/box/commands.json
trenchbridge run-plan build/box/commands.json --execute
```

Review `build/box/execution.json` and the files in `build/box/logs/` after execution. If MCC reports geometry or tag errors, fix the map, material mappings, or generated artifacts and rebuild.

This workflow currently prepares and drives the first integration test path. Scenario/tag generation is still a prototype stub, so the earliest full-map tests should focus on validating JMS structure export, source layout, material mapping, and captured MCC tool output.