from __future__ import annotations

import json
import subprocess
from pathlib import Path
from time import perf_counter
from typing import Any


def run_command_plan(plan_path: Path, execute: bool = False, include_launch: bool = False) -> dict[str, object]:
    commands = json.loads(plan_path.read_text(encoding="utf-8"))
    if not isinstance(commands, list):
        raise ValueError("command plan must be a JSON list")

    output_dir = plan_path.parent
    logs_dir = output_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []
    completed: set[str] = set()
    failed = False

    for command in commands:
        if not isinstance(command, dict):
            raise ValueError("command plan entries must be JSON objects")
        name = str(command.get("name", "unnamed"))
        log_path = logs_dir / f"{_safe_log_name(name)}.log"
        dependencies = [str(dependency) for dependency in command.get("depends_on", [])]

        if name == "launch" and not include_launch:
            results.append(_result(command, "skipped", log_path, reason="launch requires --include-launch"))
            continue
        if failed:
            results.append(_result(command, "blocked", log_path, reason="previous step failed"))
            continue
        missing_dependencies = [dependency for dependency in dependencies if dependency not in completed]
        if missing_dependencies:
            failed = True
            results.append(_result(command, "blocked", log_path, reason=f"missing dependencies: {', '.join(missing_dependencies)}"))
            continue
        if not execute:
            results.append(_result(command, "planned", log_path))
            completed.add(name)
            continue

        step_result = _execute_step(command, log_path)
        results.append(step_result)
        if step_result["status"] == "succeeded":
            completed.add(name)
        else:
            failed = True

    execution = {
        "plan": str(plan_path),
        "execute": execute,
        "include_launch": include_launch,
        "logs_dir": str(logs_dir),
        "steps": results,
        "status": "failed" if any(step["status"] in {"failed", "blocked"} for step in results) else "ok",
    }
    (output_dir / "execution.json").write_text(json.dumps(execution, indent=2) + "\n", encoding="utf-8")
    return execution


def _execute_step(command: dict[str, Any], log_path: Path) -> dict[str, object]:
    name = str(command.get("name", "unnamed"))
    start = perf_counter()
    try:
        if "shell" in command:
            completed = subprocess.run(
                str(command["shell"]),
                cwd=_working_directory(command),
                shell=True,
                text=True,
                capture_output=True,
                check=False,
            )
            command_line: list[str] | str = str(command["shell"])
        else:
            command_line = [str(part) for part in command.get("command", [])]
            if not command_line:
                raise ValueError(f"command step {name!r} has no command")
            completed = subprocess.run(
                command_line,
                cwd=_working_directory(command),
                text=True,
                capture_output=True,
                check=False,
            )
    except OSError as exc:
        elapsed = perf_counter() - start
        log_path.write_text(str(exc) + "\n", encoding="utf-8")
        return _result(command, "failed", log_path, exit_code=None, elapsed_seconds=elapsed, reason=str(exc))

    elapsed = perf_counter() - start
    log_path.write_text(_format_log(command_line, completed.stdout, completed.stderr), encoding="utf-8")
    return _result(
        command,
        "succeeded" if completed.returncode == 0 else "failed",
        log_path,
        exit_code=completed.returncode,
        elapsed_seconds=elapsed,
    )


def _working_directory(command: dict[str, Any]) -> str | None:
    working_directory = command.get("working_directory")
    if not working_directory:
        return None
    path = Path(str(working_directory))
    return str(path) if path.exists() else None


def _format_log(command_line: list[str] | str, stdout: str, stderr: str) -> str:
    if isinstance(command_line, list):
        rendered_command = " ".join(command_line)
    else:
        rendered_command = command_line
    return f"command: {rendered_command}\n\n[stdout]\n{stdout}\n[stderr]\n{stderr}"


def _result(
    command: dict[str, Any],
    status: str,
    log_path: Path,
    exit_code: int | None = None,
    elapsed_seconds: float | None = None,
    reason: str | None = None,
) -> dict[str, object]:
    result: dict[str, object] = {
        "name": str(command.get("name", "unnamed")),
        "status": status,
        "log": str(log_path),
    }
    if exit_code is not None:
        result["exit_code"] = exit_code
    if elapsed_seconds is not None:
        result["elapsed_seconds"] = round(elapsed_seconds, 6)
    if reason is not None:
        result["reason"] = reason
    return result


def _safe_log_name(name: str) -> str:
    return "".join(character if character.isalnum() or character in {"-", "_"} else "_" for character in name)