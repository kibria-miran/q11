"""Heavy Shield-Bearer enemy: blocks frontal light/arrow hits, vulnerable to Heavy/behind/jump."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class ShieldBearerState(Enum):
    IDLE = auto()
    APPROACH = auto()
    BASH_WINDUP = auto()
    BASH_ACTIVE = auto()
    BASH_RECOVERY = auto()
    STUNNED = auto()
    HURT = auto()
    DEAD = auto()


@dataclass
class ShieldBearer:
    x: float = 500.0
    y: float = 400.0
    width: int = 32
    height: int = 48
    facing: int = -1
    hp: int = 7
    max_hp: int = 7
    speed: float = 65.0
    vision_range: float = 150.0
    sight_vertical_px: float = 64.0
    melee_vertical_px: float = 40.0

    state: ShieldBearerState = ShieldBearerState.IDLE
    state_frames: int = 0
    attack_damage: int = 2
    hit_dealt: bool = False

    def take_damage(
        self,
        amount: int,
        from_front: bool = True,
        is_heavy: bool = False,
        is_jump_attack: bool = False,
    ) -> bool:
        """Returns True if damage landed, False if blocked by tower shield."""
        if self.state == ShieldBearerState.DEAD:
            return False
        if (
            self.state != ShieldBearerState.STUNNED
            and from_front
            and not is_heavy
            and not is_jump_attack
        ):
            return False
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.state = ShieldBearerState.DEAD
            self.state_frames = 30
        else:
            self.state = ShieldBearerState.HURT
            self.state_frames = 12
        return True

    def stun(self, frames: int) -> None:
        if self.state != ShieldBearerState.DEAD:
            self.state = ShieldBearerState.STUNNED
            self.state_frames = frames

    def update(self, dt: float, player_x: float, player_y: float | None = None) -> bool:
        if self.state == ShieldBearerState.DEAD:
            return False
        dx = player_x - self.x
        dist = abs(dx)
        vertically_in_sight = (
            player_y is None or abs(player_y - self.y) <= self.sight_vertical_px
        )

        if self.state in (ShieldBearerState.STUNNED, ShieldBearerState.HURT, ShieldBearerState.BASH_RECOVERY):
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = ShieldBearerState.APPROACH
            return False

        if self.state == ShieldBearerState.IDLE:
            if dist <= self.vision_range and vertically_in_sight:
                self.state = ShieldBearerState.APPROACH
            return False

        if self.state == ShieldBearerState.APPROACH:
            self.facing = 1 if dx >= 0 else -1
            if dist <= 46 and vertically_in_sight:
                self.state = ShieldBearerState.BASH_WINDUP
                self.state_frames = 24
                self.hit_dealt = False
            else:
                self.x += self.facing * self.speed * dt
            return False

        if self.state == ShieldBearerState.BASH_WINDUP:
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = ShieldBearerState.BASH_ACTIVE
                self.state_frames = 8
            return False

        if self.state == ShieldBearerState.BASH_ACTIVE:
            self.state_frames -= 1
            did_hit = False
            vertically_in_melee = (
                player_y is None or abs(player_y - self.y) <= self.melee_vertical_px
            )
            if not self.hit_dealt and dist <= 54 and vertically_in_melee:
                self.hit_dealt = True
                did_hit = True
            if self.state_frames <= 0:
                self.state = ShieldBearerState.BASH_RECOVERY
                self.state_frames = 30
            return did_hit

        return False
