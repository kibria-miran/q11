"""Fixed-timestep 60 FPS game loop with delta clamping and hitstop support."""

from __future__ import annotations

FIXED_DT: float = 1.0 / 60.0
MAX_FRAME_DT: float = 0.25


class FixedTimestepLoop:
    """Accumulates elapsed time and steps simulation at a strict 60 Hz."""

    def __init__(self, dt: float = FIXED_DT, max_dt: float = MAX_FRAME_DT) -> None:
        self.dt = dt
        self.max_dt = max_dt
        self.accumulator = 0.0
        self.hitstop_frames = 0

    def trigger_hitstop(self, frames: int) -> None:
        """Pause entity/physics updates for `frames` ticks."""
        if frames > self.hitstop_frames:
            self.hitstop_frames = frames

    def step(self, elapsed: float, update_fn, render_fn=None) -> int:
        """Advance simulation by `elapsed` seconds. Returns number of fixed ticks run."""
        clamped = min(max(elapsed, 0.0), self.max_dt)
        self.accumulator += clamped
        ticks = 0

        while self.accumulator >= self.dt:
            if self.hitstop_frames > 0:
                self.hitstop_frames -= 1
            else:
                update_fn(self.dt)
            self.accumulator -= self.dt
            ticks += 1

        if render_fn is not None:
            render_fn()
        return ticks
