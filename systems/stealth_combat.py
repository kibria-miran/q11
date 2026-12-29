"""Stealth backstab rules: crouched OR in Shadow Zone, enemy IDLE/PATROL, from behind."""

from __future__ import annotations

from entities.archer import ArcherState
from entities.shield_bearer import ShieldBearerState
from entities.swordsman import SwordsmanState

BACKSTAB_DAMAGE: int = 6


def can_backstab(
    player_x: float,
    player_crouching: bool,
    in_shadow_zone: bool,
    enemy,
    reach_px: float = 48.0,
    player_y: float | None = None,
    melee_vertical_px: float = 40.0,
) -> bool:
    if not (player_crouching or in_shadow_zone):
        return False
    if enemy.state not in (
        SwordsmanState.IDLE,
        SwordsmanState.PATROL,
        ArcherState.IDLE,
        ShieldBearerState.IDLE,
    ):
        return False
    dx = player_x - enemy.x
    if abs(dx) > reach_px:
        return False
    if player_y is not None and abs(player_y - enemy.y) > melee_vertical_px:
        return False
    # Player must be behind enemy (opposite of enemy.facing)
    return (dx * enemy.facing) < 0
