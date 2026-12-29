"""Level state: tile collisions (floor/wall/ceiling/spikes), shadow zones, and Altars."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Rect:
    x: float
    y: float
    w: float
    h: float

    def overlaps(self, other: Rect) -> bool:
        return (
            self.x < other.x + other.w
            and self.x + self.w > other.x
            and self.y < other.y + other.h
            and self.y + self.h > other.y
        )


class Level:
    def __init__(self, data: dict) -> None:
        self.id: str = data["id"]
        self.name: str = data["name"]
        self.next_stage: str | None = data.get("next_stage")
        self.tile_size: int = data["tile_size"]
        self.width_tiles: int = data["width_tiles"]
        self.height_tiles: int = data["height_tiles"]
        self.tiles: list[list[int]] = data["tiles"]
        self.player_spawn: dict = data.get("player_spawn", {"x": 64, "y": 416})
        self.spawns: list[dict] = data.get("spawns", [])
        self.shadow_zones: list[Rect] = [
            Rect(z["x"], z["y"], z["w"], z["h"]) for z in data.get("shadow_zones", [])
        ]
        self.altars: list[dict] = data.get("altars", [])
        self.seals: list[dict] = data.get("seals", [])
        self.npcs: list[dict] = data.get("npcs", [])
        self.transitions: list[dict] = data.get("transitions", [])
        self.collected_seals: set[str] = set()
        self.active_altar_id: str | None = None
        self.crumble_timers: dict[tuple[int, int], int] = {}
        self.crumble_respawn: dict[tuple[int, int], int] = {}
        self.last_safe_pos: tuple[float, float] = (
            float(self.player_spawn["x"]),
            float(self.player_spawn["y"] + self.tile_size - 48),
        )
        self.respawn_pos: tuple[float, float] = self.last_safe_pos

    def is_in_shadow(self, x: float, y: float, w: int, h: int) -> bool:
        box = Rect(x, y, w, h)
        return any(box.overlaps(z) for z in self.shadow_zones)

    def get_nearby_altar(self, x: float, y: float, radius: float = 48.0) -> dict | None:
        for altar in self.altars:
            if abs(altar["x"] - x) <= radius and abs(altar["y"] - y) <= radius:
                return altar
        return None

    def get_nearby_merchant(self, x: float, y: float, radius: float = 48.0) -> dict | None:
        for npc in self.npcs:
            if npc["type"] == "merchant" and abs(npc["x"] - x) <= radius and abs(npc["y"] - y) <= radius:
                return npc
        return None

    def buy_health_vial(self, player, shards: int, cost: int = 30, heal: int = 3) -> tuple[bool, int]:
        if shards < cost or player.hp >= player.max_hp:
            return False, shards
        player.hp = min(player.max_hp, player.hp + heal)
        return True, shards - cost

    def activate_altar(self, altar_id: str, player) -> bool:
        for altar in self.altars:
            if altar["id"] == altar_id:
                self.active_altar_id = altar_id
                self.respawn_pos = (
                    float(altar["x"]),
                    float(altar["y"] + self.tile_size - 48),
                )
                player.hp = player.max_hp
                player.stamina = player.max_stamina
                return True
        return False

    def is_solid_at(self, x: float, y: float) -> bool:
        tx = int(x // self.tile_size)
        ty = int(y // self.tile_size)
        if 0 <= ty < self.height_tiles and 0 <= tx < self.width_tiles:
            return self.tiles[ty][tx] in (1, 7)
        return True

    def is_ground_at(self, x: float, y: float) -> bool:
        tx = int(x // self.tile_size)
        ty = int(y // self.tile_size)
        if 0 <= ty < self.height_tiles and 0 <= tx < self.width_tiles:
            return self.tiles[ty][tx] in (1, 2, 5, 7)
        return False

    def is_ladder_at(self, x: float, y: float) -> bool:
        tx = int(x // self.tile_size)
        ty = int(y // self.tile_size)
        if 0 <= ty < self.height_tiles and 0 <= tx < self.width_tiles:
            return self.tiles[ty][tx] == 3
        return False

    def respawn_archers(self) -> list:
        from entities.archer import Archer

        return [
            Archer(
                x=float(s["x"]),
                y=float(s["y"] + self.tile_size - 48),
                facing=int(s.get("facing", -1)),
            )
            for s in self.spawns
            if s["type"] == "archer"
        ]

    def respawn_shield_bearers(self) -> list:
        from entities.shield_bearer import ShieldBearer

        return [
            ShieldBearer(
                x=float(s["x"]),
                y=float(s["y"] + self.tile_size - 48),
                facing=int(s.get("facing", -1)),
            )
            for s in self.spawns
            if s["type"] == "shield_bearer"
        ]

    def respawn_at_altar(self, player) -> list:
        from entities.swordsman import Swordsman

        player.x, player.y = self.respawn_pos
        player.vx = 0.0
        player.vy = 0.0
        player.hp = player.max_hp
        player.stamina = player.max_stamina
        return [
            Swordsman(
                x=float(s["x"]),
                y=float(s["y"] + self.tile_size - 48),
                facing=int(s.get("facing", -1)),
            )
            for s in self.spawns
            if s["type"] == "swordsman"
        ]

    def break_cracked_wall_near(self, x: float, y: float, facing: int, reach: float = 56.0) -> bool:
        ts = self.tile_size
        check_x = int((x + facing * reach) // ts)
        check_y = int((y + 24) // ts)
        for dy in (-1, 0, 1):
            ty = check_y + dy
            if 0 <= ty < self.height_tiles and 0 <= check_x < self.width_tiles:
                if self.tiles[ty][check_x] == 7:
                    # Break entire vertical cracked-wall column
                    for clear_y in range(self.height_tiles):
                        if self.tiles[clear_y][check_x] == 7:
                            self.tiles[clear_y][check_x] = 0
                    return True
        return False

    def update_hazards(self) -> None:
        for pos in list(self.crumble_timers):
            self.crumble_timers[pos] -= 1
            if self.crumble_timers[pos] <= 0:
                del self.crumble_timers[pos]
                tx, ty = pos
                self.tiles[ty][tx] = 0
                self.crumble_respawn[pos] = 180

        for pos in list(self.crumble_respawn):
            self.crumble_respawn[pos] -= 1
            if self.crumble_respawn[pos] <= 0:
                del self.crumble_respawn[pos]
                tx, ty = pos
                self.tiles[ty][tx] = 5

    def resolve_tile_collisions(self, entity, prev_x: float, prev_y: float) -> int:
        """Resolve AABB collisions (solid=1, one-way=2, cracked=7, spike=4). Returns spike damage."""
        ts = self.tile_size
        spike_dmg = 0
        entity.on_ground = False

        left = max(0, int(entity.x // ts))
        right = min(self.width_tiles - 1, int((entity.x + entity.width - 1) // ts))
        top = max(0, int(entity.y // ts))
        bottom = min(self.height_tiles - 1, int((entity.y + entity.height) // ts))

        for ty in range(top, bottom + 1):
            for tx in range(left, right + 1):
                tile = self.tiles[ty][tx]
                tile_x = tx * ts
                tile_y = ty * ts

                if tile in (1, 7):  # Solid or Cracked Wall
                    if entity.vy >= 0 and prev_y + entity.height <= tile_y + 8:
                        entity.y = float(tile_y - entity.height)
                        entity.vy = 0.0
                        entity.on_ground = True
                        self.last_safe_pos = (entity.x, entity.y)
                    elif entity.vy < 0 and prev_y >= tile_y + ts - 8:
                        entity.y = float(tile_y + ts)
                        entity.vy = 0.0
                    elif prev_x + entity.width <= tile_x + 8:
                        entity.x = float(tile_x - entity.width)
                        entity.vx = 0.0
                    elif prev_x >= tile_x + ts - 8:
                        entity.x = float(tile_x + ts)
                        entity.vx = 0.0
                elif tile in (2, 5):  # One-way platform or Crumbling floor
                    if entity.vy >= 0 and prev_y + entity.height <= tile_y + 6:
                        entity.y = float(tile_y - entity.height)
                        entity.vy = 0.0
                        entity.on_ground = True
                        if tile == 5 and (tx, ty) not in self.crumble_timers:
                            self.crumble_timers[(tx, ty)] = 30
                elif tile == 4:  # Spikes
                    spike_dmg = 2

        if spike_dmg > 0:
            if getattr(entity, "invuln_frames", 0) == 0:
                entity.hp = max(0, entity.hp - spike_dmg)
                if hasattr(entity, "invuln_frames"):
                    entity.invuln_frames = 30
            else:
                spike_dmg = 0
            entity.x, entity.y = self.last_safe_pos
            entity.vx = 0.0
            entity.vy = 0.0
        if getattr(entity, "on_ground", False):
            entity.coyote_frames = 6
        return spike_dmg
