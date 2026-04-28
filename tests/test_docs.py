from __future__ import annotations

from pathlib import Path


def test_readme_starts_with_project_heading() -> None:
    assert Path("README.md").read_text(encoding="utf-8").splitlines()[0] == "# TrenchBridge"