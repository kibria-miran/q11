"""JSON level loader."""

from __future__ import annotations

import json
from pathlib import Path


def level_exists(level_id: str, base_dir: Path | None = None) -> bool:
    root = base_dir or Path(__file__).resolve().parent.parent
    return (root / "data" / "levels" / f"{level_id}.json").is_file()


def load_level_json(level_id: str, base_dir: Path | None = None) -> dict:
    root = base_dir or Path(__file__).resolve().parent.parent
    path = root / "data" / "levels" / f"{level_id}.json"
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)
