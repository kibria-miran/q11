"""Citadel Archer enemy and parry-reflectable Arrow projectile."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto


class ArcherState(Enum):
    IDLE = auto()
    REPOSITION = auto()
    AIM_WINDUP = auto()
    RECOVERY = auto()
    STUNNED = auto()
    HURT = auto()
    DEAD = auto()


@dataclass
class Arrow:
    x: float
    y: float
    vx: float
    damage: int = 2
    lifetime: float = 1.8
    reflected: bool = False
    active: bool = True

    def update(self, dt: float) -> None:
        if not self.active:
            return
        self.x += self.vx * dt
        self.lifetime -= dt
        if self.lifetime <= 0.0:
            self.active = False

    def reflect(self) -> None:
        self.vx = -self.vx
        self.damage = 3
        self.reflected = True
        self.lifetime = 1.8


@dataclass
class Archer:
    x: float = 540.0
    y: float = 400.0
    vx: float = 0.0
    vy: float = 0.0
    width: int = 28
    height: int = 48
    facing: int = -1
    on_ground: bool = True
    hp: int = 3
    max_hp: int = 3
    speed: float = 80.0
    vision_range: float = 280.0
    sight_vertical_px: float = 64.0
    melee_vertical_px: float = 40.0

    state: ArcherState = ArcherState.IDLE
    state_frames: int = 0
    awareness: float = 0.0

    def take_damage(self, amount: int) -> None:
        if self.state == ArcherState.DEAD:
            return
        self.hp = max(0, self.hp - amount)
        if self.hp == 0:
            self.state = ArcherState.DEAD
            self.state_frames = 30
        else:
            self.state = ArcherState.HURT
            self.state_frames = 12

    def update(
        self,
        dt: float,
        player_x: float,
        player_y: float | None = None,
        in_shadow: bool = False,
        player_crouching: bool = False,
    ) -> Arrow | None:
        """Update Archer AI. Returns an Arrow when fired, else None."""
        if self.state == ArcherState.DEAD:
            return None

        self.vy = min(self.vy + 1400.0 * dt, 620.0)
        self.y += self.vy * dt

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

        if self.state in (ArcherState.STUNNED, ArcherState.HURT, ArcherState.RECOVERY):
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = ArcherState.REPOSITION
            return None

        if self.state == ArcherState.IDLE:
            if in_cone:
                rate = 90.0 * (0.45 if (in_shadow or player_crouching) else 1.0)
                self.awareness = min(100.0, self.awareness + rate * dt)
            else:
                self.awareness = max(0.0, self.awareness - 25.0 * dt)
            if self.awareness >= 100.0:
                self.state = ArcherState.REPOSITION
            return None

        # Only face player once detected
        self.facing = 1 if dx >= 0 else -1

        if self.state == ArcherState.REPOSITION:
            if dist < 90.0:
                # Retreat away from player
                self.x -= self.facing * self.speed * dt
                return None
            if dist > 240.0:
                # Move closer into 150-240px sweet spot
                self.x += self.facing * self.speed * dt
                return None
            if 150.0 <= dist <= 240.0 and vertically_in_sight:
                self.state = ArcherState.AIM_WINDUP
                self.state_frames = 28
                return None
            # Between 90 and 150: back up slightly toward 150
            self.x -= self.facing * (self.speed * 0.6) * dt
            return None

        if self.state == ArcherState.AIM_WINDUP:
            if not vertically_in_sight:
                self.state = ArcherState.REPOSITION
                self.state_frames = 0
                return None
            self.state_frames -= 1
            if self.state_frames <= 0:
                self.state = ArcherState.RECOVERY
                self.state_frames = 30
                return Arrow(
                    x=self.x + (self.width if self.facing == 1 else -8),
                    y=self.y + 16,
                    vx=self.facing * 340.0,
                    damage=2,
                    lifetime=1.8,
                )
            return None

        return None
