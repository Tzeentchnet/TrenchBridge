from __future__ import annotations

import json
import sys
from pathlib import Path

from trenchbridge.cli import main
from trenchbridge.halo1.execution import run_command_plan


def test_run_command_plan_dry_run_writes_execution_metadata(tmp_path: Path) -> None:
    plan_path = tmp_path / "commands.json"
    plan_path.write_text(
        json.dumps(
            [
                {"name": "structure", "command": ["missing-tool", "structure"], "working_directory": str(tmp_path)},
                {"name": "launch", "shell": "missing-launch", "depends_on": ["structure"]},
            ]
        ),
        encoding="utf-8",
    )

    execution = run_command_plan(plan_path)

    assert execution["status"] == "ok"
    assert execution["execute"] is False
    assert execution["steps"] == [
        {"name": "structure", "status": "planned", "log": str(tmp_path / "logs" / "structure.log")},
        {
            "name": "launch",
            "status": "skipped",
            "log": str(tmp_path / "logs" / "launch.log"),
            "reason": "launch requires --include-launch",
        },
    ]
    assert json.loads((tmp_path / "execution.json").read_text(encoding="utf-8")) == execution


def test_run_command_plan_execute_captures_step_logs(tmp_path: Path) -> None:
    plan_path = tmp_path / "commands.json"
    plan_path.write_text(
        json.dumps(
            [
                {
                    "name": "hello",
                    "command": [sys.executable, "-c", "print('hello from plan')"],
                    "working_directory": str(tmp_path),
                }
            ]
        ),
        encoding="utf-8",
    )

    execution = run_command_plan(plan_path, execute=True)

    assert execution["status"] == "ok"
    assert execution["steps"][0]["status"] == "succeeded"
    assert execution["steps"][0]["exit_code"] == 0
    assert "hello from plan" in (tmp_path / "logs" / "hello.log").read_text(encoding="utf-8")


def test_run_plan_cli_dry_run(tmp_path: Path) -> None:
    plan_path = tmp_path / "commands.json"
    plan_path.write_text(json.dumps([{"name": "structure", "command": ["missing-tool"]}]), encoding="utf-8")

    exit_code = main(["run-plan", str(plan_path)])

    assert exit_code == 0
    assert (tmp_path / "execution.json").exists()