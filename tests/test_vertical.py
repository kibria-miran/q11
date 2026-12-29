"""Tests for vertical melee/sight gating: guards cannot hit or see across ledges."""

import os

import pygame

import main
from entities.archer import Archer, ArcherState
from entities.shield_bearer import ShieldBearer, ShieldBearerState
from entities.swordsman import Swordsman, SwordsmanState
from systems.stealth_combat import can_backstab


def test_config_vertical_thresholds():
    cfg = main.load_config()
    assert cfg["melee_vertical_px"] == 40
    assert cfg["sight_vertical_px"] == 64


def _active_swordsman() -> Swordsman:
    s = Swordsman(x=200.0, facing=1)
    s.state = SwordsmanState.ATTACK_ACTIVE
    s.state_frames = 6
    s.hit_dealt = False
    return s


def _active_shield_bearer() -> ShieldBearer:
    sb = ShieldBearer(x=200.0, facing=1)
    sb.state = ShieldBearerState.BASH_ACTIVE
    sb.state_frames = 8
    sb.hit_dealt = False
    return sb


def test_swordsman_melee_vertical_gate():
    far = _active_swordsman()
    assert far.update(1 / 60, player_x=220.0, player_y=far.y + 200.0) is False

    near = _active_swordsman()
    assert near.update(1 / 60, player_x=220.0, player_y=near.y) is True


def test_shield_bearer_melee_vertical_gate():
    far = _active_shield_bearer()
    assert far.update(1 / 60, player_x=220.0, player_y=far.y + 200.0) is False

    near = _active_shield_bearer()
    assert near.update(1 / 60, player_x=220.0, player_y=near.y) is True


def test_backstab_vertical_gate():
    enemy = Swordsman(x=200.0, facing=1, state=SwordsmanState.IDLE)
    assert can_backstab(170.0, True, False, enemy, player_y=enemy.y + 200.0) is False
    assert can_backstab(170.0, True, False, enemy, player_y=enemy.y) is True


def test_no_awareness_gain_at_dy_200():
    swordsman = Swordsman(x=200.0, facing=1)
    for _ in range(60):
        swordsman.update(1 / 60, player_x=190.0, player_y=swordsman.y + 200.0)
    assert swordsman.awareness == 0.0
    assert swordsman.state == SwordsmanState.IDLE

    archer = Archer(x=400.0, facing=-1)
    for _ in range(60):
        archer.update(1 / 60, player_x=250.0, player_y=archer.y + 200.0)
    assert archer.awareness == 0.0
    assert archer.state == ArcherState.IDLE

    shield_bearer = ShieldBearer(x=200.0, facing=1)
    shield_bearer.update(1 / 60, player_x=220.0, player_y=shield_bearer.y + 200.0)
    assert shield_bearer.state == ShieldBearerState.IDLE


def _vertical_level(dy: float) -> dict:
    tiles = [[0] * 12 for _ in range(8)]
    tiles[3] = [1] * 12  # floor directly under the player spawn
    return {
        "id": "stage_02",
        "name": "Vertical Test",
        "tile_size": 32,
        "width_tiles": 12,
        "height_tiles": 8,
        "tiles": tiles,
        "player_spawn": {"x": 64, "y": 64},
        "spawns": [{"type": "swordsman", "x": 96, "y": 64 + dy, "facing": -1}],
        "altars": [],
        "seals": [],
        "shadow_zones": [],
        "npcs": [],
        "transitions": [],
    }


def _run_loop_with_swordsman_at(monkeypatch, dy: float) -> dict:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"

    level_data = _vertical_level(dy)
    real_load = main.load_level_json
    loads = []

    def fake_load(stage_id: str):
        loads.append(stage_id)
        if len(loads) == 1:
            return level_data
        return real_load(stage_id)

    recorded = {"player_y": [], "damage": []}
    real_update = main.Swordsman.update

    def spy_update(self, dt, player_x, player_y=None, in_shadow=False):
        recorded["player_y"].append(player_y)
        return real_update(self, dt, player_x, player_y=player_y, in_shadow=in_shadow)

    real_take_damage = main.Swordsman.take_damage

    def spy_take_damage(self, amount):
        recorded["damage"].append(amount)
        return real_take_damage(self, amount)

    frames = {"n": 0}

    def fake_event_get():
        frames["n"] += 1
        if frames["n"] == 1:
            return [pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_j})]
        if frames["n"] >= 40:
            return [pygame.event.Event(pygame.QUIT)]
        return []

    monkeypatch.setattr(main, "load_level_json", fake_load)
    monkeypatch.setattr(main.Swordsman, "update", spy_update)
    monkeypatch.setattr(main.Swordsman, "take_damage", spy_take_damage)
    monkeypatch.setattr(pygame.event, "get", fake_event_get)

    main.run_m2_stage_01()
    return recorded


def test_real_loop_passes_player_y_and_no_damage_at_dy_200(monkeypatch):
    recorded = _run_loop_with_swordsman_at(monkeypatch, 200.0)
    assert recorded["player_y"]
    assert all(abs(y - 48.0) < 0.001 for y in recorded["player_y"])
    assert recorded["damage"] == []


def test_real_loop_deals_damage_at_dy_0(monkeypatch):
    recorded = _run_loop_with_swordsman_at(monkeypatch, 0.0)
    assert recorded["player_y"]
    assert all(abs(y - 48.0) < 0.001 for y in recorded["player_y"])
    assert recorded["damage"]
