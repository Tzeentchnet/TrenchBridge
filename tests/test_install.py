from __future__ import annotations

import json
from pathlib import Path

from trenchbridge.cli import main
from trenchbridge.halo1.install import install_source_tree


def test_install_source_tree_dry_run_lists_files_without_copying(tmp_path: Path) -> None:
    build_dir = tmp_path / "build" / "box"
    source_file = build_dir / "data" / "levels" / "trenchbridge" / "box" / "box.jms"
    source_file.parent.mkdir(parents=True)
    source_file.write_text("jms", encoding="utf-8")
    data_dir = tmp_path / "mcc" / "data"

    result = install_source_tree(build_dir, data_dir)

    assert result["status"] == "planned"
    assert result["files"] == [
        {
            "source": str(source_file),
            "destination": str(data_dir / "levels" / "trenchbridge" / "box" / "box.jms"),
            "bytes": 3,
            "copied": False,
        }
    ]
    assert not (data_dir / "levels" / "trenchbridge" / "box" / "box.jms").exists()
    assert json.loads((build_dir / "install.json").read_text(encoding="utf-8")) == result


def test_install_source_tree_execute_copies_files(tmp_path: Path) -> None:
    build_dir = tmp_path / "build" / "box"
    source_file = build_dir / "data" / "levels" / "trenchbridge" / "box" / "box.jms"
    source_file.parent.mkdir(parents=True)
    source_file.write_text("jms", encoding="utf-8")
    data_dir = tmp_path / "mcc" / "data"

    result = install_source_tree(build_dir, data_dir, execute=True)

    destination = data_dir / "levels" / "trenchbridge" / "box" / "box.jms"
    assert result["status"] == "installed"
    assert result["files"][0]["copied"] is True
    assert destination.read_text(encoding="utf-8") == "jms"


def test_install_source_cli_dry_run(tmp_path: Path) -> None:
    build_dir = tmp_path / "build" / "box"
    source_file = build_dir / "data" / "levels" / "trenchbridge" / "box" / "box.jms"
    source_file.parent.mkdir(parents=True)
    source_file.write_text("jms", encoding="utf-8")
    profile = tmp_path / "profile.toml"
    profile.write_text(
        f"""
        [toolchain]
        tool_exe = "{(tmp_path / 'tool.exe').as_posix()}"
        tags_dir = "{(tmp_path / 'tags').as_posix()}"
        data_dir = "{(tmp_path / 'mcc' / 'data').as_posix()}"
        """,
        encoding="utf-8",
    )

    exit_code = main(["install-source", str(build_dir), "--profile", str(profile)])

    assert exit_code == 0
    assert (build_dir / "install.json").exists()