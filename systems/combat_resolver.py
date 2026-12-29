"""Combat resolution: 12-frame hybrid parry, guard block, and riposte."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class ParryOutcome(Enum):
    NONE = auto()
    PERFECT_PARRY = auto()
    STANDARD_PARRY = auto()
    GUARD_BLOCK = auto()
    GUARD_BREAK = auto()


@dataclass(frozen=True)
class HitResolution:
    outcome: ParryOutcome
    damage_to_player: int
    stamina_cost: int
    hitstop_frames: int
    attacker_stun_frames: int
    riposte_opened: bool


def resolve_incoming_hit(
    raw_damage: int,
    parry_active: bool,
    parry_frame: int,
    player_stamina: float,
    parry_window_mult: float = 1.0,
) -> HitResolution:
    """Resolve an enemy melee hit against the player's parry/block state.

    Hybrid 12f Parry Window (at 1.0x):
      - Frames 1..5:  PERFECT_PARRY (0 stam, 0 dmg, 8f hitstop, 45f stun, riposte)
      - Frames 6..12: STANDARD_PARRY (10 stam, 0 dmg, 4f hitstop, 20f stagger)
      - Frame > 12:   GUARD_BLOCK (70% dmg reduction, 20 stam; 0 stam -> GUARD_BREAK)
    """
    if not parry_active:
        return HitResolution(
            outcome=ParryOutcome.NONE,
            damage_to_player=raw_damage,
            stamina_cost=0,
            hitstop_frames=4,
            attacker_stun_frames=0,
            riposte_opened=False,
        )

    perfect_end = max(1, round(5 * parry_window_mult))
    standard_end = max(perfect_end + 1, round(12 * parry_window_mult))

    if 1 <= parry_frame <= perfect_end:
        return HitResolution(
            outcome=ParryOutcome.PERFECT_PARRY,
            damage_to_player=0,
            stamina_cost=0,
            hitstop_frames=8,
            attacker_stun_frames=45,
            riposte_opened=True,
        )

    if perfect_end < parry_frame <= standard_end:
        if player_stamina >= 10:
            return HitResolution(
                outcome=ParryOutcome.STANDARD_PARRY,
                damage_to_player=0,
                stamina_cost=10,
                hitstop_frames=4,
                attacker_stun_frames=20,
                riposte_opened=False,
            )

    # Guard Block (held past parry window or insufficient stamina for standard parry)
    reduced_dmg = max(1, round(raw_damage * 0.30)) if raw_damage > 0 else 0
    if player_stamina < 20:
        return HitResolution(
            outcome=ParryOutcome.GUARD_BREAK,
            damage_to_player=raw_damage,
            stamina_cost=int(player_stamina),
            hitstop_frames=6,
            attacker_stun_frames=0,
            riposte_opened=False,
        )

    return HitResolution(
        outcome=ParryOutcome.GUARD_BLOCK,
        damage_to_player=reduced_dmg,
        stamina_cost=20,
        hitstop_frames=3,
        attacker_stun_frames=0,
        riposte_opened=False,
    )
