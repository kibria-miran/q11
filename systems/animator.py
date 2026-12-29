"""Frame-driven sprite animation and hit-flash support (GDD 6.2)."""

from __future__ import annotations

from dataclasses import dataclass, field

import pygame


@dataclass
class Animation:
    """A named sequence of equally-spaced sprite frames."""

    name: str
    frames: list[pygame.Surface]
    fps: float = 10.0
    loop: bool = True

    def __post_init__(self) -> None:
        if not self.frames:
            raise ValueError(f"Animation {self.name!r} has no frames")
        self.fps = max(0.001, float(self.fps))

    @property
    def frame_count(self) -> int:
        return len(self.frames)

    @property
    def duration(self) -> float:
        return self.frame_count / self.fps

    def frame_at(self, elapsed: float) -> pygame.Surface:
        index = int(max(0.0, elapsed) * self.fps)
        if self.loop:
            index %= len(self.frames)
        else:
            index = min(index, len(self.frames) - 1)
        return self.frames[index]


class Animator:
    """Plays named animations for one entity and draws the current frame.

    Also owns a short white-silhouette flash used when an entity is hit.
    """

    _flash_cache: dict[tuple[int, bool], pygame.Surface] = {}

    def __init__(self, animations: dict[str, Animation], initial: str = "idle") -> None:
        if not animations:
            raise ValueError("Animator requires at least one animation")
        self.animations = animations
        self.initial = initial if initial in animations else next(iter(animations))
        self.current_name: str = self.initial
        self.current: Animation = animations[self.initial]
        self.elapsed: float = 0.0
        self.finished: bool = False
        self.flash_timer: float = 0.0
        self.flash_duration: float = 0.0
        self.speed: float = 1.0

    def play(self, name: str, *, restart: bool = False) -> None:
        """Switch to animation `name`. Restarts only if different or `restart`."""
        if name not in self.animations:
            return
        if name != self.current_name or restart:
            self.current_name = name
            self.current = self.animations[name]
            self.elapsed = 0.0
            self.finished = False

    def restart(self) -> None:
        self.elapsed = 0.0
        self.finished = False

    def update(self, dt: float) -> None:
        dt = max(0.0, dt)
        if self.flash_timer > 0.0:
            self.flash_timer = max(0.0, self.flash_timer - dt)
        if self.finished:
            return
        self.elapsed += dt * self.speed
        if not self.current.loop and self.elapsed >= self.current.duration:
            self.elapsed = self.current.duration
            self.finished = True

    def trigger_flash(self, duration: float = 0.12) -> None:
        self.flash_duration = max(0.01, float(duration))
        self.flash_timer = self.flash_duration

    @property
    def is_flashing(self) -> bool:
        return self.flash_timer > 0.0

    @property
    def frame_index(self) -> int:
        count = self.current.frame_count
        idx = int(self.elapsed * self.current.fps)
        if self.current.loop:
            return idx % count
        return min(idx, count - 1)

    @property
    def frame(self) -> pygame.Surface:
        return self.current.frames[self.frame_index]

    def _white_silhouette(self, frame: pygame.Surface, flip: bool) -> pygame.Surface:
        key = (id(frame), flip)
        cached = self._flash_cache.get(key)
        if cached is not None:
            return cached
        white = frame.copy()
        # BLEND_RGB_MAX turns every opaque pixel white while preserving alpha.
        white.fill((255, 255, 255), special_flags=pygame.BLEND_RGB_MAX)
        if flip:
            white = pygame.transform.flip(white, True, False)
        self._flash_cache[key] = white
        return white

    def draw(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        *,
        flip: bool = False,
        alpha: int = 255,
        flash: bool = False,
    ) -> pygame.Rect:
        frame = self.frame
        if self.is_flashing or flash:
            image = self._white_silhouette(frame, flip)
        elif flip:
            image = pygame.transform.flip(frame, True, False)
        else:
            image = frame
        if alpha < 255:
            image = image.copy()
            image.set_alpha(max(0, alpha))
        return surface.blit(image, (int(x), int(y)))
