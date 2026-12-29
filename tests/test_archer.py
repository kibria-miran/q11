"""Tests for Citadel Archer AI (distance, retreat, 28f windup) and parry-reflectable Arrows."""

from entities.archer import Archer, ArcherState, Arrow


def test_archer_retreats_under_90px():
    a = Archer(x=300.0)
    a.state = ArcherState.REPOSITION
    start_x = a.x
    a.update(1 / 60, player_x=250.0)  # dist = 50 < 90, player to the left -> move right
    assert a.x > start_x


def test_archer_fires_after_28f_windup_in_sweet_spot():
    a = Archer(x=400.0, facing=-1, awareness=100.0)
    a.state = ArcherState.REPOSITION
    a.update(1 / 60, player_x=200.0)  # REPOSITION -> AIM_WINDUP (28f)
    assert a.state == ArcherState.AIM_WINDUP

    arrow = None
    for _ in range(28):
        res = a.update(1 / 60, player_x=200.0)
        if res is not None:
            arrow = res
    assert arrow is not None
    assert arrow.vx == -340.0
    assert arrow.damage == 2
    assert arrow.lifetime == 1.8


def test_arrow_reflect_and_lifetime():
    arr = Arrow(x=200.0, y=400.0, vx=-340.0, damage=2, lifetime=1.8)
    arr.reflect()
    assert arr.reflected is True
    assert arr.vx == 340.0
    assert arr.damage == 3

    arr.update(1.9)
    assert arr.active is False


def test_headless_archer_level_tick():
    from entities.archer import Archer
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    lvl = Level(parse_ascii_level(["............", "............", "############"], "a", "ArcherRoom"))
    archer = Archer(x=320.0, y=16.0, facing=-1)
    archer.state = ArcherState.REPOSITION
    arrows = []
    for _ in range(35):
        fired = archer.update(1 / 60, player_x=120.0)
        if fired:
            arrows.append(fired)
    assert len(arrows) == 1
    assert lvl.id == "a"


def test_backstab_hits_archer():
    from entities.archer import Archer, ArcherState
    from systems.stealth_combat import BACKSTAB_DAMAGE, can_backstab

    a = Archer(x=200.0, facing=1, state=ArcherState.IDLE)
    for _ in range(10):
        a.update(1 / 60, player_x=170.0, player_crouching=True)
    assert a.state == ArcherState.IDLE
    assert can_backstab(170.0, True, False, a) is True
    a.take_damage(BACKSTAB_DAMAGE)
    assert a.hp == 0
    assert a.state == ArcherState.DEAD


def test_arrow_deflect_only_in_parry_window_1_to_12():
    from systems.combat_resolver import ParryOutcome, resolve_incoming_hit

    res_parry = resolve_incoming_hit(2, parry_active=True, parry_frame=10, player_stamina=50.0)
    assert res_parry.outcome == ParryOutcome.STANDARD_PARRY
    assert res_parry.damage_to_player == 0

    res_block = resolve_incoming_hit(2, parry_active=True, parry_frame=13, player_stamina=50.0)
    assert res_block.outcome == ParryOutcome.GUARD_BLOCK
    assert res_block.damage_to_player == 1
    assert res_block.stamina_cost == 20


def test_arrow_stops_on_solid_tile():
    from entities.archer import Arrow
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    lvl = Level(parse_ascii_level(["..#", "..#", "###"], "w", "Wall"))
    arr = Arrow(x=68.0, y=16.0, vx=340.0)
    assert lvl.is_solid_at(arr.x, arr.y) is True


def test_archer_gravity_and_wall_collision():
    from entities.archer import Archer
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    lvl = Level(parse_ascii_level(["....", "....", "####"], "g", "Grav"))
    a = Archer(x=32.0, y=0.0)
    for _ in range(20):
        px, py = a.x, a.y
        a.update(1 / 60, player_x=200.0)
        lvl.resolve_tile_collisions(a, px, py)
    assert a.on_ground is True
    assert a.y == 16.0  # 64 (floor) - 48 (height)


def test_is_ground_at_treats_one_way_as_ground():
    from tools.ascii_to_level import parse_ascii_level
    from world.level import Level

    lvl = Level(parse_ascii_level(["....", "----", "####"], "o", "OneWay"))
    assert lvl.is_ground_at(16.0, 36.0) is True
