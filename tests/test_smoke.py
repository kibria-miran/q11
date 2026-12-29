"""Headless smoke test for main.run_m2_stage_01()."""

import os
import pygame
import main


def test_main_runs_60_frames_without_crash(monkeypatch):
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"

    frame_count = {"n": 0}

    def fake_event_get():
        frame_count["n"] += 1
        if frame_count["n"] <= 60:
            return []
        return [pygame.event.Event(pygame.QUIT)]

    monkeypatch.setattr(pygame.event, "get", fake_event_get)
    main.run_m2_stage_01()
    assert frame_count["n"] == 61


def test_r_resets_current_stage_without_altar(monkeypatch):
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"

    real_load = main.load_level_json
    requested_ids = []

    def fake_load(stage_id: str):
        requested_ids.append(stage_id)
        if len(requested_ids) == 1:
            return real_load("stage_02")
        return real_load(stage_id)

    events_queue = [
        [pygame.event.Event(pygame.KEYDOWN, {"key": pygame.K_r})],
        [pygame.event.Event(pygame.QUIT)],
    ]

    def fake_event_get():
        return events_queue.pop(0) if events_queue else [pygame.event.Event(pygame.QUIT)]

    monkeypatch.setattr(main, "load_level_json", fake_load)
    monkeypatch.setattr(pygame.event, "get", fake_event_get)
    main.run_m2_stage_01()
    assert len(requested_ids) == 2
    assert requested_ids[1] == "stage_02"
