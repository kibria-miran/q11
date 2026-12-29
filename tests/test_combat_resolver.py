"""Pytest suite for M1 12-frame hybrid parry, Player moveset, and FixedTimestepLoop."""

from core.loop import FixedTimestepLoop
from entities.player import Player
from systems.combat_resolver import ParryOutcome, resolve_incoming_hit


def test_perfect_parry_frames_1_to_5():
    for frame in range(1, 6):
        res = resolve_incoming_hit(
            raw_damage=2, parry_active=True, parry_frame=frame, player_stamina=100.0
        )
        assert res.outcome == ParryOutcome.PERFECT_PARRY
        assert res.damage_to_player == 0
        assert res.stamina_cost == 0
        assert res.hitstop_frames == 8
        assert res.attacker_stun_frames == 45
        assert res.riposte_opened is True


def test_standard_parry_frames_6_to_12():
    for frame in range(6, 13):
        res = resolve_incoming_hit(
            raw_damage=2, parry_active=True, parry_frame=frame, player_stamina=100.0
        )
        assert res.outcome == ParryOutcome.STANDARD_PARRY
        assert res.damage_to_player == 0
        assert res.stamina_cost == 10
        assert res.hitstop_frames == 4
        assert res.attacker_stun_frames == 20
        assert res.riposte_opened is False


def test_guard_block_after_frame_12():
    res = resolve_incoming_hit(
        raw_damage=10, parry_active=True, parry_frame=13, player_stamina=50.0
    )
    assert res.outcome == ParryOutcome.GUARD_BLOCK
    assert res.damage_to_player == 3
    assert res.stamina_cost == 20
    assert res.riposte_opened is False


def test_guard_break_on_low_stamina():
    res = resolve_incoming_hit(
        raw_damage=4, parry_active=True, parry_frame=15, player_stamina=10.0
    )
    assert res.outcome == ParryOutcome.GUARD_BREAK
    assert res.damage_to_player == 4


def test_unparried_hit():
    res = resolve_incoming_hit(
        raw_damage=2, parry_active=False, parry_frame=0, player_stamina=100.0
    )
    assert res.outcome == ParryOutcome.NONE
    assert res.damage_to_player == 2


def test_easy_difficulty_parry_multiplier():
    res_perf = resolve_incoming_hit(
        raw_damage=2,
        parry_active=True,
        parry_frame=8,
        player_stamina=100.0,
        parry_window_mult=1.5,
    )
    assert res_perf.outcome == ParryOutcome.PERFECT_PARRY


def test_player_light_attack_active_frames_6_to_9():
    p = Player()
    assert p.start_light_attack() is True
    assert p.stamina == 85.0  # 15 stamina cost
    active_ticks = []
    for tick in range(20):
        if p.is_attack_active:
            active_ticks.append(tick)
        p.update(1 / 60, 0, False)
    assert active_ticks == [6, 7, 8, 9]


def test_player_riposte_on_heavy_key():
    p = Player()
    p.riposte_window_frames = 45
    assert p.start_heavy_attack() is True
    assert p.attack_damage == 5
    assert p.riposte_window_frames == 0


def test_player_roll_iframes_2_to_11():
    p = Player()
    assert p.start_roll() is True
    invuln_ticks = []
    for tick in range(1, 17):
        if p.is_roll_invulnerable:
            invuln_ticks.append(tick)
        p.update(1 / 60, 0, False)
    assert invuln_ticks == list(range(2, 12))


def test_player_parry_anti_spam_cooldown():
    p = Player()
    assert p.start_parry(cooldown_sec=0.4) is True
    p.release_parry()
    assert p.start_parry(cooldown_sec=0.4) is False  # blocked by 0.4s cooldown


def test_hitstop_skips_update_but_calls_render():
    loop = FixedTimestepLoop()
    loop.trigger_hitstop(2)
    updates = 0
    renders = 0

    def upd(_dt):
        nonlocal updates
        updates += 1

    def rnd():
        nonlocal renders
        renders += 1

    loop.step(2 / 60, upd, rnd)
    assert updates == 0
    assert renders == 1


def test_cannot_attack_while_parrying():
    p = Player()
    assert p.start_parry() is True
    assert p.start_light_attack() is False
    assert p.start_heavy_attack() is False


def test_parry_starts_at_frame_1_after_first_update():
    p = Player()
    assert p.start_parry() is True
    p.update(1 / 60, 0, False)
    assert p.parry_frame == 1


def test_guard_block_never_deals_zero_on_1_dmg():
    res = resolve_incoming_hit(
        raw_damage=1, parry_active=True, parry_frame=13, player_stamina=50.0
    )
    assert res.outcome == ParryOutcome.GUARD_BLOCK
    assert res.damage_to_player == 1


def test_variable_jump_height_cuts_upward_velocity():
    p = Player()
    p.update(1 / 60, 0, True)
    assert p.vy < 0
    prev_vy = p.vy
    p.release_jump()
    assert p.vy == prev_vy * 0.5


def test_stamina_regen_blocked_during_guard_break():
    p = Player(stamina=0.0, guard_break_frames=30)
    p.update(1 / 60, 0, False)
    assert p.stamina == 0.0
