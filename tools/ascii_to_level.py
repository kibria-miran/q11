"""Convert ASCII stage maps into data/levels/stage_0X.json with reachability checks."""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path

TILE_MAP = {
    ".": 0,  # Air
    "#": 1,  # Solid
    "-": 2,  # One-Way Platform
    "H": 3,  # Ladder
    "^": 4,  # Spikes
    "~": 5,  # Crumbling Floor
    "L": 6,  # Ledge Grab
    "B": 7,  # Cracked Wall (breakable with Heavy)
    "S": 0,  # Air + Shadow Zone
}

ENTITY_CHARS = {
    "P": "player",
    "s": "swordsman",
    "r": "swordsman_right",
    "a": "archer",
    "b": "shield_bearer",
    "w": "sand_wraith",
    "W": "iron_warden",
    "V": "vizier",
    "A": "altar",
    "R": "royal_seal",
    "M": "merchant",
    "C": "chronicler",
    "N": "lore_note",
}


def parse_ascii_level(
    ascii_lines: list[str],
    level_id: str,
    name: str,
    tile_size: int = 32,
    next_stage: str | None = None,
) -> dict:
    height = len(ascii_lines)
    width = max(len(line) for line in ascii_lines) if height else 0
    tiles: list[list[int]] = []
    shadow_zones: list[dict] = []
    altars: list[dict] = []
    seals: list[dict] = []
    spawns: list[dict] = []
    npcs: list[dict] = []
    notes: list[dict] = []
    transitions: list[dict] = []
    player_spawn = {"x": 64, "y": 416}

    for row_idx, raw_line in enumerate(ascii_lines):
        line = raw_line.ljust(width, ".")
        tile_row: list[int] = []
        for col_idx, ch in enumerate(line):
            px = col_idx * tile_size
            py = row_idx * tile_size
            tile_row.append(TILE_MAP.get(ch, 0))

            if ch == "S":
                shadow_zones.append({"x": px, "y": py, "w": tile_size, "h": tile_size})
            elif ch == "P":
                player_spawn = {"x": px, "y": py}
            elif ch == "A":
                altars.append({"id": f"altar_{len(altars) + 1}", "x": px, "y": py})
            elif ch == "R":
                seals.append({"id": f"{level_id}_seal_{len(seals) + 1}", "x": px, "y": py})
            elif ch in ("s", "r", "a", "b", "w", "W", "V"):
                etype = "swordsman" if ch in ("s", "r") else ENTITY_CHARS[ch]
                facing = 1 if ch == "r" else -1
                spawns.append({"type": etype, "x": px, "y": py, "facing": facing})
            elif ch in ("M", "C"):
                npcs.append({"type": ENTITY_CHARS[ch], "x": px, "y": py})
            elif ch == "N":
                notes.append({"id": f"note_{len(notes) + 1}", "x": px, "y": py})
            elif ch == "D":
                transitions.append({"x": px, "y": py, "w": tile_size, "h": tile_size * 2})
        tiles.append(tile_row)

    return {
        "id": level_id,
        "name": name,
        "next_stage": next_stage,
        "tile_size": tile_size,
        "width_tiles": width,
        "height_tiles": height,
        "player_spawn": player_spawn,
        "tiles": tiles,
        "shadow_zones": shadow_zones,
        "altars": altars,
        "seals": seals,
        "spawns": spawns,
        "npcs": npcs,
        "notes": notes,
        "transitions": transitions,
    }


def is_standable(tiles: list[list[int]], x: int, y: int) -> bool:
    h = len(tiles)
    w = len(tiles[0]) if h else 0
    if not (0 <= x < w and 0 <= y < h):
        return False
    if tiles[y][x] in (1, 4, 7):  # Inside solid, spike, or cracked wall
        return False
    if y + 1 < h and tiles[y + 1][x] in (1, 2, 5):  # Standing on solid/one-way/crumble
        return True
    return tiles[y][x] == 3  # On ladder


def find_reachable_tiles(level_data: dict, max_jump_w: int = 4, max_jump_h: int = 2) -> set[tuple[int, int]]:
    """BFS reachability from player_spawn enforcing 4-wide / 2-high jump limits."""
    tiles = level_data["tiles"]
    ts = level_data["tile_size"]
    h = level_data["height_tiles"]
    w = level_data["width_tiles"]
    sx = level_data["player_spawn"]["x"] // ts
    sy = level_data["player_spawn"]["y"] // ts

    visited: set[tuple[int, int]] = {(sx, sy)}
    q: deque[tuple[int, int]] = deque([(sx, sy)])

    while q:
        cx, cy = q.popleft()
        # Walk left/right, climb ladder, drop down, or jump up to max_jump_w / max_jump_h
        for dx in range(-max_jump_w, max_jump_w + 1):
            for dy in range(-max_jump_h, 4):  # Can fall further than jump height
                nx, ny = cx + dx, cy + dy
                if not (0 <= nx < w and 0 <= ny < h) or (nx, ny) in visited:
                    continue
                if tiles[ny][nx] in (1, 4, 7):
                    continue
                # Simple clearance: if jumping/moving, target must be standable or ladder
                if is_standable(tiles, nx, ny):
                    visited.add((nx, ny))
                    q.append((nx, ny))
    return visited


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    ascii_path = root / "data" / "levels" / "stage_01.ascii"
    out_path = root / "data" / "levels" / "stage_01.json"
    lines = ascii_path.read_text(encoding="utf-8").splitlines()
    data = parse_ascii_level(lines, "stage_01", "The Sunken Dungeons", next_stage="stage_02")
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Generated {out_path} ({data['width_tiles']}x{data['height_tiles']})")
