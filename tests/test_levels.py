"""Tests for level JSON loading and 4-wide/2-high Seal & Altar reachability."""

import json
from pathlib import Path

from tools.ascii_to_level import find_reachable_tiles


def test_stage_01_loads_and_has_required_entities():
    path = Path(__file__).resolve().parent.parent / "data" / "levels" / "stage_01.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["id"] == "stage_01"
    assert data["width_tiles"] == 90
    assert data["height_tiles"] == 17
    assert len(data["altars"]) == 1
    assert len(data["seals"]) == 3
    assert len(data["spawns"]) >= 3
    assert data["spawns"][0]["facing"] == 1  # First Swordsman faces away from spawn
    assert len(data["shadow_zones"]) > 0


def test_stage_01_all_seals_and_altars_reachable():
    path = Path(__file__).resolve().parent.parent / "data" / "levels" / "stage_01.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    ts = data["tile_size"]
    reachable = find_reachable_tiles(data, max_jump_w=4, max_jump_h=2)

    for altar in data["altars"]:
        ax, ay = altar["x"] // ts, altar["y"] // ts
        assert (ax, ay) in reachable, f"Altar {altar['id']} at ({ax}, {ay}) unreachable"

    for seal in data["seals"]:
        sx, sy = seal["x"] // ts, seal["y"] // ts
        assert (sx, sy) in reachable, f"Seal {seal['id']} at ({sx}, {sy}) unreachable"


def test_camera_clamp_and_shake():
    from core.camera import Camera

    cam = Camera(viewport_w=960, viewport_h=540, level_w=2880, level_h=544)
    cam.update(1 / 60, target_x=0, target_y=0, facing=-1)
    assert cam.x >= 0.0 and cam.y >= 0.0
    cam.add_trauma(1.0)
    assert cam.trauma == 1.0
    cam.update(0.2, target_x=500, target_y=300, facing=1)
    assert cam.trauma < 1.0


def test_level_shadow_zone_and_altar():
    from entities.player import Player
    from world.level import Level
    from world.level_loader import load_level_json

    lvl = Level(load_level_json("stage_01"))
    z = lvl.shadow_zones[0]
    assert lvl.is_in_shadow(z.x, z.y, 28, 48) is True
    assert lvl.is_in_shadow(0, 0, 28, 48) is False

    p = Player(hp=3, stamina=10.0)
    altar = lvl.altars[0]
    assert lvl.activate_altar(altar["id"], p) is True
    assert p.hp == p.max_hp
    assert p.stamina == p.max_stamina


def test_stealth_backstab_conditions():
    from entities.swordsman import Swordsman, SwordsmanState
    from systems.stealth_combat import BACKSTAB_DAMAGE, can_backstab

    enemy = Swordsman(x=200.0, facing=1, state=SwordsmanState.IDLE)
    # Behind enemy (x=170 < 200) and crouched -> True
    assert can_backstab(170.0, True, False, enemy) is True
    # In front of enemy (x=220 > 200) -> False
    assert can_backstab(220.0, True, False, enemy) is False
    # Not crouched and not in shadow -> False
    assert can_backstab(170.0, False, False, enemy) is False
    # In shadow zone -> True
    assert can_backstab(170.0, False, True, enemy) is True
    assert BACKSTAB_DAMAGE == 6


def test_wall_ceiling_collision_and_spike_damage():
    from entities.player import Player
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    # 6x5 test room with ceiling, wall, floor, and spike
    ascii_map = [
        "######",
        "#....#",
        "#...^#",
        "######",
    ]
    lvl = Level(parse_ascii_level(ascii_map, "test", "Test Room"))
    p = Player(x=32.0, y=48.0, vy=-100.0)
    # Ceiling hit
    lvl.resolve_tile_collisions(p, prev_x=32.0, prev_y=32.0)
    assert p.y >= 32.0

    # Wall hit on left
    p2 = Player(x=24.0, y=48.0, vx=-100.0, vy=0.0)
    lvl.resolve_tile_collisions(p2, prev_x=32.0, prev_y=48.0)
    assert p2.x == 32.0

    # Spike hit at x=128, y=64
    p3 = Player(x=128.0, y=64.0, hp=10)
    dmg = lvl.resolve_tile_collisions(p3, prev_x=96.0, prev_y=64.0)
    assert dmg == 2
    assert p3.hp == 8


def test_player_level_integration_stand_jump_walk():
    from entities.player import Player
    from world.level import Level
    from world.level_loader import load_level_json

    lvl = Level(load_level_json("stage_01"))
    p = Player(
        x=float(lvl.player_spawn["x"]),
        y=float(lvl.player_spawn["y"] + lvl.tile_size - 48),
    )
    start_x, start_y = p.x, p.y

    # Stand 5 frames
    for _ in range(5):
        px, py = p.x, p.y
        p.update(1 / 60, 0, False, floor_y=None)
        lvl.resolve_tile_collisions(p, px, py)
    assert p.on_ground is True
    assert p.y == start_y

    # Jump and track peak height (>60px)
    min_y = p.y
    for i in range(40):
        px, py = p.x, p.y
        p.update(1 / 60, 0, i == 0, floor_y=None)
        lvl.resolve_tile_collisions(p, px, py)
        min_y = min(min_y, p.y)
    assert start_y - min_y > 60.0

    # Walk right > 100px
    for _ in range(35):
        px, py = p.x, p.y
        p.update(1 / 60, 1, False, floor_y=None)
        lvl.resolve_tile_collisions(p, px, py)
    assert p.x - start_x > 100.0


def test_swordsman_alert_walks_and_returns_idle():
    from entities.swordsman import Swordsman, SwordsmanState

    s = Swordsman(x=200.0, facing=1)
    # Player in front at x=300 for 30 frames (0.5s * 90 = 45 awareness -> ALERT)
    for _ in range(30):
        s.update(1 / 60, player_x=300.0)
    assert s.state == SwordsmanState.ALERT
    assert s.last_known_x == 300.0

    # Player moves out of sight (behind at x=50) -> Swordsman walks toward 300, then returns IDLE after 180f
    start_x = s.x
    for _ in range(185):
        s.update(1 / 60, player_x=50.0)
    assert s.x > start_x
    assert s.state == SwordsmanState.IDLE


def test_swordsman_approach_gives_up_after_180f():
    from entities.swordsman import Swordsman, SwordsmanState

    s = Swordsman(x=200.0, facing=1, state=SwordsmanState.APPROACH, awareness=100.0)
    for _ in range(180):
        s.update(1 / 60, player_x=1000.0)
    assert s.state == SwordsmanState.IDLE
    assert s.awareness == 0.0


def test_altar_respawn_and_enemy_reset():
    from entities.player import Player
    from world.level import Level
    from world.level_loader import load_level_json

    lvl = Level(load_level_json("stage_01"))
    p = Player(x=0.0, y=0.0, hp=0)
    altar = lvl.altars[0]
    assert lvl.activate_altar(altar["id"], p) is True
    p.hp = 0
    enemies = lvl.respawn_at_altar(p)
    assert p.hp == p.max_hp
    assert p.x == float(altar["x"])
    assert len(enemies) == 4


def test_spike_hit_grants_30f_iframes():
    from entities.player import Player
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    lvl = Level(parse_ascii_level(["######", "#...^#", "######"], "s", "Spike"))
    p = Player(x=128.0, y=32.0, hp=10)
    dmg = lvl.resolve_tile_collisions(p, prev_x=96.0, prev_y=32.0)
    assert dmg == 2
    assert p.hp == 8
    assert p.invuln_frames == 30


def test_stage_02_loads_and_all_seals_altars_reachable():
    path = Path(__file__).resolve().parent.parent / "data" / "levels" / "stage_02.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["id"] == "stage_02"
    assert data["width_tiles"] == 100
    assert data["height_tiles"] == 17
    assert len(data["altars"]) == 1
    assert len(data["seals"]) == 3
    swordsmen = [s for s in data["spawns"] if s["type"] == "swordsman"]
    archers = [s for s in data["spawns"] if s["type"] == "archer"]
    assert len(swordsmen) == 5
    assert len(archers) == 3

    ts = data["tile_size"]
    reachable = find_reachable_tiles(data, max_jump_w=4, max_jump_h=2)
    for altar in data["altars"]:
        assert (altar["x"] // ts, altar["y"] // ts) in reachable
    for seal in data["seals"]:
        assert (seal["x"] // ts, seal["y"] // ts) in reachable


def test_crumbling_tile_collapses_after_30f_and_respawns_after_180f():
    from entities.player import Player
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    lvl = Level(parse_ascii_level(["....", "~~~~", "####"], "c", "Crumble"))
    p = Player(x=16.0, y=-16.0, vy=10.0)
    lvl.resolve_tile_collisions(p, prev_x=16.0, prev_y=-20.0)
    assert (0, 1) in lvl.crumble_timers

    for _ in range(30):
        lvl.update_hazards()
    assert lvl.tiles[1][0] == 0

    for _ in range(180):
        lvl.update_hazards()
    assert lvl.tiles[1][0] == 5


def test_ladder_climb_reaches_stage_03_seal_1():
    from entities.player import Player
    from world.level import Level
    from world.level_loader import load_level_json

    lvl = Level(load_level_json("stage_03"))
    seal_1 = lvl.seals[0]
    p = Player(x=float(seal_1["x"]), y=400.0)
    p.on_ladder = True
    for _ in range(160):
        p.update(1 / 60, 0, False, floor_y=None, climb_dir=-1)
    assert p.y <= float(seal_1["y"])


def test_unique_seal_ids_across_stages():
    from world.level import Level
    from world.level_loader import load_level_json

    l1 = Level(load_level_json("stage_01"))
    l2 = Level(load_level_json("stage_02"))
    collected = {l1.seals[0]["id"]}
    collected.add(l2.seals[0]["id"])
    assert len(collected) == 2
    assert l1.seals[0]["id"].startswith("stage_01_seal_")
    assert l2.seals[0]["id"].startswith("stage_02_seal_")


def test_merchant_buy_health_vial():
    from entities.player import Player
    from world.level import Level
    from world.level_loader import load_level_json

    lvl = Level(load_level_json("stage_02"))
    p = Player(hp=5, max_hp=10)
    bought, shards = lvl.buy_health_vial(p, shards=40)
    assert bought is True
    assert p.hp == 8
    assert shards == 10


def test_missing_next_stage_does_not_crash():
    from world.level_loader import level_exists

    assert level_exists("stage_99") is False


def test_stage_03_loads_and_all_seals_altars_reachable():
    path = Path(__file__).resolve().parent.parent / "data" / "levels" / "stage_03.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["id"] == "stage_03"
    assert data["width_tiles"] == 100
    assert len(data["altars"]) == 1
    assert len(data["seals"]) == 3
    ts = data["tile_size"]
    reachable = find_reachable_tiles(data, max_jump_w=4, max_jump_h=2)
    for altar in data["altars"]:
        assert (altar["x"] // ts, altar["y"] // ts) in reachable
    for seal in data["seals"]:
        assert (seal["x"] // ts, seal["y"] // ts) in reachable


def test_crumbling_tile_collapses_after_30f_and_respawns_after_180f():
    from entities.player import Player
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    lvl = Level(parse_ascii_level(["....", "~~~~", "####"], "c", "Crumble"))
    p = Player(x=16.0, y=-16.0, vy=10.0)
    lvl.resolve_tile_collisions(p, prev_x=16.0, prev_y=-20.0)
    assert (0, 1) in lvl.crumble_timers

    for _ in range(30):
        lvl.update_hazards()
    assert lvl.tiles[1][0] == 0

    for _ in range(180):
        lvl.update_hazards()
    assert lvl.tiles[1][0] == 5


def test_ladder_climb_reaches_stage_03_seal_1():
    from entities.player import Player
    from world.level import Level
    from world.level_loader import load_level_json

    lvl = Level(load_level_json("stage_03"))
    seal_1 = lvl.seals[0]
    p = Player(x=float(seal_1["x"]), y=400.0)
    p.on_ladder = True
    for _ in range(160):
        p.update(1 / 60, 0, False, floor_y=None, climb_dir=-1)
    assert p.y <= float(seal_1["y"])
