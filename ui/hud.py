"""In-game HUD: top-left HP pips & Stamina bar, top-right Shards & Seals."""

from __future__ import annotations

import pygame


class HUD:
    def __init__(self) -> None:
        self.font = None

    def _ensure_font(self) -> None:
        if self.font is None:
            self.font = pygame.font.SysFont("monospace", 16)

    def render(
        self,
        surface: pygame.Surface,
        hp: int,
        max_hp: int,
        stamina: float,
        max_stamina: float,
        shards: int = 0,
        seals: int = 0,
        in_shadow: bool = False,
    ) -> None:
        self._ensure_font()
        # Top-left HP pips
        for i in range(max_hp):
            color = (220, 60, 60) if i < hp else (60, 40, 45)
            pygame.draw.rect(surface, color, (20 + i * 18, 18, 14, 14))

        # Stamina bar
        pygame.draw.rect(surface, (40, 40, 50), (20, 38, 180, 10))
        fill_w = int(180 * max(0.0, min(1.0, stamina / max_stamina)))
        pygame.draw.rect(surface, (80, 220, 140), (20, 38, fill_w, 10))

        # Top-right Shards & Seals
        info = self.font.render(f"SHARDS: {shards}   SEALS: {seals}/15", True, (240, 220, 140))
        surface.blit(info, (940 - info.get_width(), 18))

        if in_shadow:
            stealth = self.font.render("[HIDDEN]", True, (160, 140, 255))
            surface.blit(stealth, (20, 54))
