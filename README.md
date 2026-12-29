# Sandglass Prince (`q11-main`)

2D Action/Stealth Platformer built with Python and Pygame. See [SANDGLASS_PRINCE_PRODUCTION_GDD.txt](SANDGLASS_PRINCE_PRODUCTION_GDD.txt) for the game design document.

## Directory Layout

- `main.py` — Game entry point
- `config.json` — Runtime configuration
- `core/` — Camera and fixed-timestep game loop
- `entities/` — Player and enemy entities (`archer`, `iron_warden`, `shield_bearer`, `swordsman`)
- `systems/` — Animator, combat resolver, placeholder sprites, stealth combat
- `world/` — Level data structures and JSON level loader
- `ui/` — HUD rendering
- `data/levels/` — Stage `.ascii` and `.json` level files
- `tools/` — Level conversion utilities (`ascii_to_level.py`)
- `tests/` — Automated test suite

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running the Game

```bash
python main.py
```

## Running Tests

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy pytest -v
```

## Regenerating Levels

```bash
python tools/ascii_to_level.py
```
