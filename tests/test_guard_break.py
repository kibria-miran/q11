"""Tests for GUARD_BREAK behavior across all attacker types via real run loop."""

import os

import pygame

import main
from entities.archer import Archer, ArcherState, Arrow
from entities.player import Player
from entities.shield_bearer import ShieldBearer, ShieldBearerState
from entities.swordsman import Swordsman, SwordsmanState
from systems.combat_resolver import ParryOutcome, resolve_incoming_hit


def _setup_headless():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    pygame.init()


def test_combat_resolver_guard_break_direct():
    """Direct test of combat resolver GUARD_BREAK logic."""
    res = resolve_incoming_hit(
        raw_damage=2,
        parry_active=True,
        parry_frame=15,
        player_stamina=5.0,
    )
    assert res.outcome == ParryOutcome.GUARD_BREAK
    assert res.damage_to_player == 2
    assert res.stamina_cost == 5


def test_combat_resolver_guard_block_direct():
    """Direct test of combat resolver GUARD_BLOCK logic."""
    res = resolve_incoming_hit(
        raw_damage=2,
        parry_active=True,
        parry_frame=15,
        player_stamina=50.0,
    )
    assert res.outcome == ParryOutcome.GUARD_BLOCK
    assert res.damage_to_player == 1
    assert res.stamina_cost == 20


def test_apply_parry_outcome_guard_break():
    """Test apply_parry_outcome helper for GUARD_BREAK."""
    from main import apply_parry_outcome
    cfg = main.load_config()
    player = Player(stamina=5.0)
    player.parry_active = True
    player.parry_frame = 15

    res = resolve_incoming_hit(
        raw_damage=2,
        parry_active=True,
        parry_frame=15,
        player_stamina=5.0,
    )
    apply_parry_outcome(player, res, cfg)

    assert player.guard_break_frames == cfg["guard_break_frames"]
    assert player.invuln_frames == cfg["invuln_frames"]
    assert player.parry_active is False


def test_apply_parry_outcome_guard_block():
    """Test apply_parry_outcome helper for GUARD_BLOCK."""
    from main import apply_parry_outcome
    cfg = main.load_config()
    player = Player(stamina=50.0)
    player.parry_active = True
    player.parry_frame = 15

    res = resolve_incoming_hit(
        raw_damage=2,
        parry_active=True,
        parry_frame=15,
        player_stamina=50.0,
    )
    apply_parry_outcome(player, res, cfg)

    assert player.guard_break_frames == 0
    assert player.invuln_frames == cfg["invuln_frames"]
    assert player.parry_active is False


def _make_minimal_stage(enemy_type: str):
    """Create a minimal stage with one enemy of the given type."""
    spawns = []
    # Player spawn at y=160 -> player y = 160 + 32 - 48 = 144
    # Floor at row 6 (y=192) -> player at y=144 is above floor
    # Enemy spawn at y=160 -> enemy y = 160 + 32 - 48 = 144 (same level as player)
    if enemy_type == "swordsman":
        spawns = [{"type": "swordsman", "x": 120, "y": 160, "facing": 1}]
    elif enemy_type == "shield_bearer":
        spawns = [{"type": "shield_bearer", "x": 120, "y": 160, "facing": 1}]
    elif enemy_type == "archer":
        spawns = [{"type": "archer", "x": 300, "y": 160, "facing": -1}]

    # Create tiles with floor at row 6 (y=192)
    tiles = [[0] * 20 for _ in range(10)]
    tiles[6] = [1] * 20  # Floor at y=6*32=192

    return {
        "id": f"test_guard_break_{enemy_type}",
        "name": "Guard Break Test",
        "tile_size": 32,
        "width_tiles": 20,
        "height_tiles": 10,
        "tiles": tiles,
        "player_spawn": {"x": 160, "y": 160},
        "spawns": spawns,
        "altars": [],
        "seals": [],
        "shadow_zones": [],
        "npcs": [],
        "transitions": [],
    }


def _patched_swordsman_init(original_init):
    """Return a patched Swordsman.__init__ that creates an attacking swordsman with delayed hit."""
    def new_init(self, x=120.0, y=224.0, facing=1, **kwargs):
        original_init(self, x=x, y=y, facing=facing, **kwargs)
        # Override to attack windup - will hit after ~16 frames (past parry window)
        self.state = SwordsmanState.ATTACK_WINDUP
        self.state_frames = 16
        self.hit_dealt = False
        self.attack_damage = 2
    return new_init


def _patched_shield_bearer_init(original_init):
    """Return a patched ShieldBearer.__init__ that creates a bashing shield bearer with delayed hit."""
    def new_init(self, x=120.0, y=224.0, facing=1, **kwargs):
        original_init(self, x=x, y=y, facing=facing, **kwargs)
        # Override to bash windup - will hit after ~24 frames (past parry window)
        self.state = ShieldBearerState.BASH_WINDUP
        self.state_frames = 24
        self.hit_dealt = False
        self.attack_damage = 2
    return new_init


def _patched_archer_init(original_init):
    """Return a patched Archer.__init__ that creates an archer ready to fire after delay."""
    def new_init(self, x=300.0, y=224.0, facing=-1, **kwargs):
        original_init(self, x=x, y=y, facing=facing, **kwargs)
        # Override to aim windup state - fire after ~28 frames
        self.state = ArcherState.AIM_WINDUP
        self.state_frames = 28
    return new_init


def _run_delayed_hit_test(monkeypatch, enemy_type: str, player_stamina: float):
    """Run a test where enemy hits after windup and player parries from start.

    Returns the player object after the hit lands.
    """
    _setup_headless()

    level_data = _make_minimal_stage(enemy_type)
    real_load = main.load_level_json
    loads = []

    def fake_load(stage_id: str):
        loads.append(stage_id)
        if len(loads) == 1:
            return level_data
        return real_load(stage_id)

    player_ref = {"p": None}
    frame_count = {"n": 0}
    parry_started = {"done": False}

    # Patch enemy constructor to create enemy with windup
    if enemy_type == "swordsman":
        monkeypatch.setattr(main.Swordsman, "__init__", _patched_swordsman_init(main.Swordsman.__init__))
    elif enemy_type == "shield_bearer":
        monkeypatch.setattr(main.ShieldBearer, "__init__", _patched_shield_bearer_init(main.ShieldBearer.__init__))
    elif enemy_type == "archer":
        monkeypatch.setattr(main.Archer, "__init__", _patched_archer_init(main.Archer.__init__))

    # Spy on player to capture state AND start parry immediately
    real_player_update = main.Player.update

    def spy_player_update(self, dt, move_dir, jump_pressed, floor_y=None, crouching=False, level_width_px=2880.0, climb_dir=0):
        player_ref["p"] = self
        if not parry_started["done"]:
            self.start_parry(0.4)
            parry_started["done"] = True
        return real_player_update(self, dt, move_dir, jump_pressed, floor_y=floor_y, crouching=crouching, level_width_px=level_width_px, climb_dir=climb_dir)

    monkeypatch.setattr(main.Player, "update", spy_player_update)

    # Monkeypatch pygame.key.get_pressed to return L as pressed
    class MockKeys:
        def __getitem__(self, key):
            if key == pygame.K_l:
                return True
            return False

    monkeypatch.setattr(pygame.key, "get_pressed", lambda: MockKeys())

    # Patch Player.__init__ to set starting stamina
    real_player_init = main.Player.__init__

    def patched_player_init(self, *args, **kwargs):
        real_player_init(self, *args, **kwargs)
        self.stamina = player_stamina
        self.max_stamina = 100.0

    monkeypatch.setattr(main.Player, "__init__", patched_player_init)

    # Event queue: quit after enough frames for hit to land
    def fake_event_get():
        frame_count["n"] += 1
        events = []
        # Swordsman: 16 windup + 6 active = 22 frames
        # Shield-Bearer: 24 windup + 8 active = 32 frames
        # Archer: 28 windup + arrow travel ~24 frames = 52 frames
        max_frames = 60
        if frame_count["n"] > max_frames:
            events.append(pygame.event.Event(pygame.QUIT))
        return events

    monkeypatch.setattr(main, "load_level_json", fake_load)
    monkeypatch.setattr(pygame.event, "get", fake_event_get)

    # Run the game loop
    main.run_m2_stage_01()

    return player_ref["p"]


def test_swordsman_guard_break_delayed_hit(monkeypatch):
    """Swordsman delayed hit (after 16f windup) with parry from start -> GUARD_BREAK at 5 stamina."""
    player = _run_delayed_hit_test(monkeypatch, "swordsman", 5.0)

    assert player is not None, "Player reference should be captured"
    # Parry started frame 1, hit ~frame 17 -> parry_frame ~17 (>12 window)
    # With 5 stamina (<20), should be GUARD_BREAK
    # Key evidence: damage taken, parry released, invuln frames set (now decremented but >0)
    assert player.hp < 10, f"Player should have taken full damage (2), hp={player.hp}"
    assert player.parry_active is False, f"parry_active should be False after GUARD_BREAK, got {player.parry_active}"
    assert player.invuln_frames > 0, f"invuln_frames should be > 0 (was set to 45), got {player.invuln_frames}"
    assert player.stamina < 5.0, f"stamina should have been consumed (was 5), got {player.stamina}"


def test_shield_bearer_guard_break_delayed_hit(monkeypatch):
    """Shield-Bearer delayed hit (after 24f windup) with parry from start -> GUARD_BREAK at 5 stamina."""
    player = _run_delayed_hit_test(monkeypatch, "shield_bearer", 5.0)

    assert player is not None, "Player reference should be captured"
    assert player.hp < 10, f"Player should have taken full damage (2), hp={player.hp}"
    assert player.parry_active is False, "parry_active should be False after GUARD_BREAK"
    assert player.invuln_frames > 0, f"invuln_frames should be > 0 (was set to 45), got {player.invuln_frames}"
    assert player.stamina < 5.0, f"stamina should have been consumed (was 5), got {player.stamina}"


def test_archer_guard_break_delayed_hit(monkeypatch):
    """Arrow delayed hit with parry from start -> GUARD_BREAK at 5 stamina."""
    player = _run_delayed_hit_test(monkeypatch, "archer", 5.0)

    assert player is not None, "Player reference should be captured"
    assert player.hp < 10, f"Player should have taken full damage (2), hp={player.hp}"
    assert player.parry_active is False, "parry_active should be False after GUARD_BREAK"
    assert player.invuln_frames > 0, f"invuln_frames should be > 0 (was set to 45), got {player.invuln_frames}"
    assert player.stamina < 5.0, f"stamina should have been consumed (was 5), got {player.stamina}"


def test_shield_bearer_guard_block_delayed_hit(monkeypatch):
    """Shield-Bearer delayed hit with parry from start and 50 stamina -> GUARD_BLOCK."""
    player = _run_delayed_hit_test(monkeypatch, "shield_bearer", 50.0)

    assert player is not None, "Player reference should be captured"
    # With 50 stamina and parry_frame ~25, should be GUARD_BLOCK
    # Key evidence: reduced damage (1), parry released, invuln frames set (now decremented but >0), no guard break
    assert player.hp == 9, f"Player should have taken reduced damage (1), hp={player.hp}"
    assert player.guard_break_frames == 0, f"guard_break_frames should be 0 for GUARD_BLOCK, got {player.guard_break_frames}"
    assert player.parry_active is False, "parry_active should be False after GUARD_BLOCK"
    assert player.invuln_frames > 0, f"invuln_frames should be > 0 (was set to 45), got {player.invuln_frames}"
    assert player.stamina == 30, f"stamina should have cost 20 (50->30), got {player.stamina}"
