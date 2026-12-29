"""Player entity for M1 Vertical Slice."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Player:
    x: float = 160.0
    y: float = 416.0
    vx: float = 0.0
    vy: float = 0.0
    width: int = 28
    height: int = 48
    facing: int = 1  # 1 = right, -1 = left

    hp: int = 10
    max_hp: int = 10
    stamina: float = 100.0
    max_stamina: float = 100.0
    stamina_regen_delay: float = 0.0

    on_ground: bool = True
    on_ladder: bool = False
    crouching: bool = False
    coyote_frames: int = 0
    invuln_frames: int = 0
    guard_break_frames: int = 0

    # Parry / Block
    parry_active: bool = False
    parry_frame: int = 0
    parry_cooldown: float = 0.0

    # Attack / Heavy / Riposte
    attack_frames: int = 0
    attack_total_frames: int = 0
    attack_active_start: int = 0
    attack_active_end: int = 0
    attack_damage: int = 0
    attack_hit_landed: bool = False
    riposte_window_frames: int = 0

    # Roll (16f total, i-frames on frames 2..11)
    roll_frames: int = 0

    @property
    def is_roll_invulnerable(self) -> bool:
        if self.roll_frames <= 0:
            return False
        elapsed = 16 - self.roll_frames + 1  # 1..16
        return 2 <= elapsed <= 11

    @property
    def is_attack_active(self) -> bool:
        if self.attack_frames <= 0:
            return False
        elapsed = self.attack_total_frames - self.attack_frames  # 0-based
        return self.attack_active_start <= elapsed <= self.attack_active_end

    def spend_stamina(self, amount: float) -> bool:
        if self.stamina < amount:
            return False
        self.stamina -= amount
        self.stamina_regen_delay = 0.6
        return True

    def start_parry(self, cooldown_sec: float = 0.4) -> bool:
        if self.guard_break_frames > 0 or self.roll_frames > 0 or self.parry_active:
            return False
        if self.parry_cooldown > 0:
            return False
        self.parry_active = True
        self.parry_frame = 0
        self.parry_cooldown = cooldown_sec
        return True

    def release_parry(self) -> None:
        self.parry_active = False
        self.parry_frame = 0

    def start_light_attack(self) -> bool:
        if (
            self.attack_frames > 0
            or self.guard_break_frames > 0
            or self.roll_frames > 0
            or self.parry_active
        ):
            return False
        if not self.spend_stamina(15):
            return False
        # Hit 1: 6f windup, 4f active (frames 6..9), 10f recovery = 20f
        self.attack_total_frames = 20
        self.attack_frames = 20
        self.attack_active_start = 6
        self.attack_active_end = 9
        self.attack_damage = 2
        self.attack_hit_landed = False
        return True

    def start_heavy_attack(self) -> bool:
        if (
            self.attack_frames > 0
            or self.guard_break_frames > 0
            or self.roll_frames > 0
            or self.parry_active
        ):
            return False
        if self.riposte_window_frames > 0:
            # Riposte: 4f windup, 6f active (frames 4..9), 14f recovery = 24f
            self.attack_total_frames = 24
            self.attack_frames = 24
            self.attack_active_start = 4
            self.attack_active_end = 9
            self.attack_damage = 5
            self.riposte_window_frames = 0
            self.attack_hit_landed = False
            return True

        if not self.spend_stamina(30):
            return False
        # Heavy: 18f windup, 6f active (frames 18..23), 22f recovery = 46f
        self.attack_total_frames = 46
        self.attack_frames = 46
        self.attack_active_start = 18
        self.attack_active_end = 23
        self.attack_damage = 4
        self.attack_hit_landed = False
        return True

    def release_jump(self) -> None:
        if self.vy < 0:
            self.vy *= 0.5

    def start_roll(self) -> bool:
        if self.roll_frames > 0 or self.guard_break_frames > 0:
            return False
        if not self.spend_stamina(25):
            return False
        self.roll_frames = 16
        self.parry_active = False
        self.parry_frame = 0
        return True

    def update(
        self,
        dt: float,
        move_dir: int,
        jump_pressed: bool,
        floor_y: float | None = 416.0,
        crouching: bool = False,
        level_width_px: float = 2880.0,
        climb_dir: int = 0,
    ) -> None:
        self.crouching = crouching and self.on_ground and self.roll_frames == 0
        if self.invuln_frames > 0:
            self.invuln_frames -= 1
        if self.guard_break_frames > 0:
            self.guard_break_frames -= 1
        if self.riposte_window_frames > 0:
            self.riposte_window_frames -= 1
        if self.parry_cooldown > 0:
            self.parry_cooldown = max(0.0, self.parry_cooldown - dt)

        if self.parry_active:
            self.parry_frame += 1

        if self.attack_frames > 0:
            self.attack_frames -= 1

        if self.roll_frames > 0:
            self.roll_frames -= 1
            self.vx = self.facing * 525.0
        elif self.guard_break_frames == 0 and not self.parry_active:
            if move_dir != 0:
                self.facing = move_dir
            speed = 100.0 if self.crouching else 220.0
            self.vx = move_dir * speed
        else:
            self.vx = 0.0

        # Jump & Gravity
        if self.on_ground:
            self.coyote_frames = 6
        elif self.coyote_frames > 0:
            self.coyote_frames -= 1

        if self.on_ladder:
            self.vy = climb_dir * 120.0
            if jump_pressed:
                self.on_ladder = False
                self.vy = -490.0
        else:
            if jump_pressed and self.coyote_frames > 0 and self.guard_break_frames == 0:
                self.vy = -490.0
                self.on_ground = False
                self.coyote_frames = 0
            self.vy = min(self.vy + 1400.0 * dt, 620.0)
        self.x = max(0.0, min(level_width_px - self.width, self.x + self.vx * dt))
        self.y += self.vy * dt

        if floor_y is not None and self.y >= floor_y:
            self.y = floor_y
            self.vy = 0.0
            self.on_ground = True

        # Stamina regen (blocked during parry or guard break)
        if self.stamina_regen_delay > 0:
            self.stamina_regen_delay = max(0.0, self.stamina_regen_delay - dt)
        elif (
            not self.parry_active
            and self.guard_break_frames == 0
            and self.stamina < self.max_stamina
        ):
            self.stamina = min(self.max_stamina, self.stamina + 35.0 * dt)
