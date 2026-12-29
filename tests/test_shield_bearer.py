"""Tests for Heavy Shield-Bearer frontal block and vulnerability rules."""

from entities.shield_bearer import ShieldBearer, ShieldBearerState


def test_shield_bearer_blocks_frontal_light_attack():
    sb = ShieldBearer(x=200.0, facing=-1)
    assert sb.take_damage(2, from_front=True, is_heavy=False) is False
    assert sb.hp == 7


def test_shield_bearer_vulnerable_to_heavy_behind_and_jump():
    sb = ShieldBearer(x=200.0, facing=-1)
    assert sb.take_damage(4, from_front=True, is_heavy=True) is True
    assert sb.hp == 3
    assert sb.take_damage(2, from_front=False, is_heavy=False) is True
    assert sb.hp == 1
    assert sb.take_damage(3, from_front=True, is_jump_attack=True) is True
    assert sb.hp == 0
    assert sb.state == ShieldBearerState.DEAD


def test_shield_bearer_spawns_in_stage_03():
    from world.level import Level
    from world.level_loader import load_level_json

    lvl = Level(load_level_json("stage_03"))
    sbs = lvl.respawn_shield_bearers()
    assert len(sbs) == 2


def test_iron_warden_sweep_and_slam():
    from entities.iron_warden import IronWarden, WardenState

    w = IronWarden(x=200.0)
    w.update(1 / 60, player_x=160.0)  # IDLE -> APPROACH
    w.update(1 / 60, player_x=160.0)  # APPROACH -> SWEEP_WINDUP (20f)
    assert w.state == WardenState.SWEEP_WINDUP
    dmg = 0
    for _ in range(21):
        dmg = max(dmg, w.update(1 / 60, player_x=160.0))
    assert dmg == 2
    assert w.hp == 14
