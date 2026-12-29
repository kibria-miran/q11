"""Palace Swordsman enemy with awareness-based AI (IDLE/PATROL/ALERT/APPROACH)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class SwordsmanState(Enum):
    IDLE = auto()
    PATROL = auto()
    ALERT = auto()
    APPROACH = auto()
    ATTACK_WINDUP = auto()
    ATTACK_ACTIVE = auto()
    ATTACK_RECOVERY = auto()
    STUNNED = auto()
    HURT = auto()
    DEAD = auto()


@dataclass
class Swordsman:
    x: float = 640.0
    y: float = 416.0
    width: int = 28
    height: int = 48
    facing: int = -1
    hp: int = 4
    max_hp: int = 4
    speed: float = 95.0

    state: SwordsmanState = SwordsmanState.IDLE
    state_frames: int = 0
    awareness: float = 0.0
    vision_range: float = 180.0
    sight_vertical_px: float = 64.0
    melee_vertical_px: float = 40.0
    last_known_x: float = 0.0
    alert_timer_frames: int = 0
    lost_sight_frames: int = 0
    attack_damage: int = 1
    hit_dealt: bool = False

    def take_damage(self, amount: int) -> None:
        if self.state == SwordsmanState.DEAD:
            return
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.state = SwordsmanState.DEAD
            self.state_frames = 30
        else:
            self.state = SwordsmanState.HURT
            self.state_frames = 12

    def stun(self, frames: int) -> None:
        if self.state == SwordsmanState.DEAD:
            return
        self.state = SwordsmanState.STUNNED
        self.state_frames = frames

    def update(self, dt: float, player_x: float, player_y: float | None = None, in_shadow: bool = False) -> bool:
        """Update Swordsman AI. Returns True on the exact frame an attack hits."""
        if self.state == SwordsmanState.DEAD:
            return False

        dx = player_x - self.x
        dist = abs(dx)
        vertically_in_sight = (
            player_y is None or abs(player_y - self.y) <= self.sight_vertical_px
        )
        in_cone = (
            (dx * self.facing >= 0)
            and (dist <= self.vision_range)
            and vertically_in_sight
        )

        if self.state in (SwordsmanState.STUNNED, SwordsmanState.HURT):
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = SwordsmanState.APPROACH
            return False

        if self.state in (SwordsmanState.IDLE, SwordsmanState.PATROL, SwordsmanState.ALERT):
            if in_cone:
                rate = 90.0 * (0.45 if in_shadow else 1.0)
                self.awareness = min(100.0, self.awareness + rate * dt)
                self.last_known_x = player_x
                self.alert_timer_frames = 180
            else:
                self.awareness = max(0.0, self.awareness - 25.0 * dt)

            if self.awareness >= 100.0:
                self.state = SwordsmanState.APPROACH
                self.lost_sight_frames = 0
            elif self.awareness >= 40.0 or (
                self.state == SwordsmanState.ALERT and self.alert_timer_frames > 0
            ):
                self.state = SwordsmanState.ALERT
                if not in_cone:
                    self.alert_timer_frames = max(0, self.alert_timer_frames - 1)
                lk_dx = self.last_known_x - self.x
                if abs(lk_dx) > 6.0:
                    self.facing = 1 if lk_dx >= 0 else -1
                    self.x += self.facing * (self.speed * 0.7) * dt
                if self.alert_timer_frames == 0 and self.awareness < 40.0:
                    self.state = SwordsmanState.IDLE
            else:
                self.state = SwordsmanState.IDLE
            return False

        if self.state == SwordsmanState.APPROACH:
            if not in_cone and dist > 60.0:
                self.lost_sight_frames += 1
                if self.lost_sight_frames >= 180:
                    self.state = SwordsmanState.IDLE
                    self.awareness = 0.0
                    self.lost_sight_frames = 0
                    return False
            else:
                self.lost_sight_frames = 0

            self.facing = 1 if dx >= 0 else -1
            if dist <= 46 and vertically_in_sight:
                self.state = SwordsmanState.ATTACK_WINDUP
                self.state_frames = 16
                self.hit_dealt = False
            else:
                self.x += self.facing * self.speed * dt
            return False

        if self.state == SwordsmanState.ATTACK_WINDUP:
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = SwordsmanState.ATTACK_ACTIVE
                self.state_frames = 6
            return False

        if self.state == SwordsmanState.ATTACK_ACTIVE:
            self.state_frames -= 1
            did_hit = False
            vertically_in_melee = (
                player_y is None or abs(player_y - self.y) <= self.melee_vertical_px
            )
            if not self.hit_dealt and dist <= 54 and vertically_in_melee:
                self.hit_dealt = True
                did_hit = True
            if self.state_frames <= 0:
                self.state = SwordsmanState.ATTACK_RECOVERY
                self.state_frames = 20
            return did_hit

        if self.state == SwordsmanState.ATTACK_RECOVERY:
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = SwordsmanState.APPROACH
            return False

        return False
