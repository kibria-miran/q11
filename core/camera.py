"""Camera with smooth lerp (0.12), 60px lookahead, and trauma-based shake."""

from __future__ import annotations

import random


class Camera:
    def __init__(
        self,
        viewport_w: int = 960,
        viewport_h: int = 540,
        level_w: int = 2880,
        level_h: int = 544,
    ) -> None:
        self.viewport_w = viewport_w
        self.viewport_h = viewport_h
        self.level_w = level_w
        self.level_h = level_h
        self.x: float = 0.0
        self.y: float = 0.0
        self.trauma: float = 0.0
        self.locked: bool = False

    def add_trauma(self, amount: float) -> None:
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt: float, target_x: float, target_y: float, facing: int = 1) -> None:
        if not self.locked:
            goal_x = target_x + facing * 60.0 - self.viewport_w * 0.5
            goal_y = target_y - self.viewport_h * 0.5
            self.x += (goal_x - self.x) * 0.12
            self.y += (goal_y - self.y) * 0.12

            max_x = max(0.0, float(self.level_w - self.viewport_w))
            max_y = max(0.0, float(self.level_h - self.viewport_h))
            self.x = max(0.0, min(max_x, self.x))
            self.y = max(0.0, min(max_y, self.y))

        if self.trauma > 0.0:
            self.trauma = max(0.0, self.trauma - 2.5 * dt)

    def get_offset(self) -> tuple[int, int]:
        if self.trauma <= 0.0:
            return int(self.x), int(self.y)
        shake = (self.trauma ** 2) * 10.0
        ox = random.uniform(-shake, shake)
        oy = random.uniform(-shake, shake)
        return int(self.x + ox), int(self.y + oy)
