"""Tests for sprite sheets, animation playback, hit flash, and prop sprites."""

import os

import pygame

from systems.animator import Animation, Animator
from systems.placeholder_sprites import (
    clear_caches,
    get_animations,
    get_arrow_surface,
    get_prop_animations,
    get_tile_sprite,
    get_vial_sprite,
)


def _setup():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.init()
    clear_caches()


def test_player_sheet_has_all_gdd_clips_and_frame_counts():
    _setup()
    anims = get_animations("player")
    expected = {
        "idle": 4, "run": 8, "jump": 2, "fall": 2, "crouch": 2, "roll": 6,
        "parry": 4, "attack_1": 5, "attack_2": 5, "attack_3": 5, "heavy": 7,
        "hurt": 3, "dead": 6,
    }
    for clip, count in expected.items():
        assert clip in anims, f"missing player clip {clip}"
        assert len(anims[clip].frames) == count, clip
        assert all(f.get_size() == (64, 64) for f in anims[clip].frames)


def test_enemy_sheets_have_required_clips():
    _setup()
    required = {
        "idle": 4, "walk": 6, "windup": 4, "active": 3,
        "rec": 4, "stunned": 3, "hurt": 2, "dead": 5,
    }
    for kind in ("swordsman", "archer", "shield_bearer", "iron_warden"):
        anims = get_animations(kind)
        for clip, count in required.items():
            assert clip in anims, (kind, clip)
            assert len(anims[clip].frames) == count, (kind, clip)
        assert all(f.get_size() == (64, 64) for a in anims.values() for f in a.frames)


def test_animator_loops_and_finishes_non_looping():
    _setup()
    s1 = pygame.Surface((4, 4), pygame.SRCALPHA)
    s2 = pygame.Surface((4, 4), pygame.SRCALPHA)
    loop = Animation("walk", [s1, s2], fps=10.0, loop=True)
    once = Animation("dead", [s1, s2], fps=10.0, loop=False)
    anim = Animator({"walk": loop, "dead": once}, initial="walk")
    assert anim.frame_index == 0
    anim.update(0.11)
    assert anim.frame_index == 1
    anim.update(0.11)
    assert anim.frame_index == 0  # wrapped

    anim.play("dead")
    anim.update(0.15)
    assert anim.frame_index == 1
    anim.update(0.5)
    assert anim.finished is True
    assert anim.frame_index == 1  # holds final frame
    anim.play("dead", restart=True)
    assert anim.finished is False
    assert anim.frame_index == 0


def test_animator_flash_turns_sprite_white_and_decays():
    _setup()
    frame = pygame.Surface((4, 4), pygame.SRCALPHA)
    frame.fill((200, 30, 30, 255))
    anim = Animator({"idle": Animation("idle", [frame], fps=1.0, loop=True)})
    anim.trigger_flash(0.1)
    assert anim.is_flashing is True
    target = pygame.Surface((8, 8), pygame.SRCALPHA)
    anim.draw(target, 0, 0)
    r, g, b, a = target.get_at((1, 1))
    assert (r, g, b) == (255, 255, 255)
    assert a == 255
    anim.update(0.2)
    assert anim.is_flashing is False
    target2 = pygame.Surface((8, 8), pygame.SRCALPHA)
    anim.draw(target2, 0, 0)
    assert target2.get_at((1, 1))[:3] == (200, 30, 30)


def test_prop_and_environment_sprites():
    _setup()
    seal = get_prop_animations("seal")["idle"]
    altar = get_prop_animations("altar")["idle"]
    assert len(seal.frames) == 8
    assert len(altar.frames) == 4
    assert all(f.get_size() == (24, 24) for f in seal.frames)
    assert all(f.get_size() == (32, 48) for f in altar.frames)
    assert get_arrow_surface(False).get_size() == (16, 8)
    assert get_arrow_surface(True).get_size() == (16, 8)
    assert get_vial_sprite().get_size() == (16, 16)
    for tile in (1, 2, 3, 4, 5, 7):
        spr = get_tile_sprite(tile)
        assert spr is not None and spr.get_size() == (32, 32)
    assert get_tile_sprite(0) is None
