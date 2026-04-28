from __future__ import annotations

import json
import shutil
from pathlib import Path


def install_source_tree(build_dir: Path, data_dir: Path, execute: bool = False) -> dict[str, object]:
    source_root = build_dir / "data"
    if not source_root.exists():
        raise ValueError(f"build source data directory does not exist: {source_root}")

    files: list[dict[str, object]] = []
    for source_path in sorted(path for path in source_root.rglob("*") if path.is_file()):
        relative_path = source_path.relative_to(source_root)
        destination_path = data_dir / relative_path
        if execute:
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, destination_path)
        files.append(
            {
                "source": str(source_path),
                "destination": str(destination_path),
                "bytes": source_path.stat().st_size,
                "copied": execute,
            }
        )

    result = {
        "build_dir": str(build_dir),
        "source_root": str(source_root),
        "data_dir": str(data_dir),
        "execute": execute,
        "files": files,
        "status": "installed" if execute else "planned",
    }
    (build_dir / "install.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result