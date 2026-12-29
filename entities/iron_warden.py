"""Stage 3 Mini-Boss: The Iron Warden (14 HP, ground_slam + shield_sweep)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class WardenState(Enum):
    IDLE = auto()
    APPROACH = auto()
    SLAM_WINDUP = auto()
    SLAM_ACTIVE = auto()
    SWEEP_WINDUP = auto()
    SWEEP_ACTIVE = auto()
    RECOVERY = auto()
    STUNNED = auto()
    DEAD = auto()


@dataclass
class IronWarden:
    x: float = 2400.0
    y: float = 400.0
    width: int = 36
    height: int = 52
    facing: int = -1
    hp: int = 14
    max_hp: int = 14
    speed: float = 75.0
    vision_range: float = 220.0

    state: WardenState = WardenState.IDLE
    state_frames: int = 0
    attack_damage: int = 2
    hit_dealt: bool = False
    use_slam_next: bool = False

    def take_damage(self, amount: int) -> None:
        if self.state == WardenState.DEAD:
            return
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.state = WardenState.DEAD

    def stun(self, frames: int) -> None:
        if self.state != WardenState.DEAD:
            self.state = WardenState.STUNNED
            self.state_frames = frames

    def update(self, dt: float, player_x: float) -> int:
        """Returns damage dealt on active hit frame, else 0."""
        if self.state == WardenState.DEAD:
            return 0
        dx = player_x - self.x
        dist = abs(dx)

        if self.state in (WardenState.STUNNED, WardenState.RECOVERY):
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = WardenState.APPROACH
            return 0

        if self.state == WardenState.IDLE:
            if dist <= self.vision_range:
                self.state = WardenState.APPROACH
            return 0

        if self.state == WardenState.APPROACH:
            self.facing = 1 if dx >= 0 else -1
            if dist <= 56:
                self.hit_dealt = False
                if self.use_slam_next:
                    self.state = WardenState.SLAM_WINDUP
                    self.state_frames = 32
                    self.attack_damage = 3
                else:
                    self.state = WardenState.SWEEP_WINDUP
                    self.state_frames = 20
                    self.attack_damage = 2
                self.use_slam_next = not self.use_slam_next
            else:
                self.x += self.facing * self.speed * dt
            return 0

        if self.state == WardenState.SLAM_WINDUP:
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = WardenState.SLAM_ACTIVE
                self.state_frames = 8
            return 0

        if self.state == WardenState.SLAM_ACTIVE:
            self.state_frames -= 1
            dmg = 0
            if not self.hit_dealt and dist <= 64:
                self.hit_dealt = True
                dmg = 3
            if self.state_frames <= 0:
                self.state = WardenState.RECOVERY
                self.state_frames = 36
            return dmg

        if self.state == WardenState.SWEEP_WINDUP:
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = WardenState.SWEEP_ACTIVE
                self.state_frames = 6
            return 0

        if self.state == WardenState.SWEEP_ACTIVE:
            self.state_frames -= 1
            dmg = 0
            if not self.hit_dealt and dist <= 56:
                self.hit_dealt = True
                dmg = 2
            if self.state_frames <= 0:
                self.state = WardenState.RECOVERY
                self.state_frames = 24
            return dmg

        return 0
