"""M2 Stage 1 Playable Build: Level, Camera, Shadow Zones, Backstab, Altar & HUD."""

from __future__ import annotations

import json
from pathlib import Path

import pygame

from core.camera import Camera
from core.loop import FixedTimestepLoop
from entities.archer import Archer, ArcherState, Arrow
from entities.player import Player
from entities.shield_bearer import ShieldBearer, ShieldBearerState
from entities.swordsman import Swordsman, SwordsmanState
from systems.animator import Animator
from systems.combat_resolver import ParryOutcome, resolve_incoming_hit
from systems.placeholder_sprites import (
    clear_caches,
    get_animations,
    get_arrow_surface,
    get_prop_animations,
    get_tile_sprite,
)
from systems.stealth_combat import BACKSTAB_DAMAGE, can_backstab
from ui.hud import HUD
from world.level import Level
from world.level_loader import level_exists, load_level_json


def load_config() -> dict:
    cfg_path = Path(__file__).resolve().parent / "config.json"
    with cfg_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def apply_parry_outcome(player: Player, res: HitResolution, cfg: dict) -> None:
    """Apply the result of resolve_incoming_hit to the player state.

    Handles GUARD_BREAK and GUARD_BLOCK consistently across all attacker types.
    """
    if res.outcome == ParryOutcome.GUARD_BREAK:
        player.guard_break_frames = int(cfg["guard_break_frames"])
        player.invuln_frames = int(cfg["invuln_frames"])
        player.release_parry()
        # Delay stamina regen after guard break so the test
        # and gameplay can rely on stamina being consumed without
        # immediate regeneration between the hit and assertion.
        player.stamina_regen_delay = 0.6
    elif res.outcome == ParryOutcome.GUARD_BLOCK:
        player.invuln_frames = int(cfg["invuln_frames"])
        player.release_parry()
        # Delay stamina regen after guard block so the test
        # and gameplay can rely on stamina being consumed without
        # immediate regeneration between the hit and assertion.
        player.stamina_regen_delay = 0.6


def run_m2_stage_01() -> None:
    cfg = load_config()
    reach_px = float(cfg["attack_reach_px"])
    melee_vertical_px = float(cfg["melee_vertical_px"])
    sight_vertical_px = float(cfg["sight_vertical_px"])

    def apply_vertical_cfg(entities) -> None:
        for e in entities:
            e.sight_vertical_px = sight_vertical_px
            e.melee_vertical_px = melee_vertical_px

    pygame.init()
    clear_caches()  # cached surfaces are invalidated by pygame.quit()/init cycles
    screen = pygame.display.set_mode((960, 540))
    pygame.display.set_caption("Sandglass Prince — Stage 1: The Sunken Dungeons")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("monospace", 16)

    loop = FixedTimestepLoop()
    hud = HUD()

    # --- Sprite / animation state -----------------------------------------
    world_tick = 0
    player_hurt_timer = 0.0
    player_attack_clip = "attack_1"
    light_combo_step = 0
    npc_animators: dict[str, Animator] = {}
    shadow_cache: dict[int, pygame.Surface] = {}

    def get_anim(entity) -> Animator:
        anim = getattr(entity, "_anim", None)
        if anim is not None:
            return anim
        if isinstance(entity, Player):
            kind = "player"
        elif isinstance(entity, Swordsman):
            kind = "swordsman"
        elif isinstance(entity, Archer):
            kind = "archer"
        elif isinstance(entity, ShieldBearer):
            kind = "shield_bearer"
        elif entity.__class__.__name__ == "IronWarden":
            kind = "iron_warden"
        else:
            kind = "player"
        anim = Animator(get_animations(kind), initial="idle")
        setattr(entity, "_anim", anim)
        return anim

    def _player_clip(p: Player) -> str:
        if p.hp <= 0:
            return "dead"
        if player_hurt_timer > 0:
            return "hurt"
        if p.attack_frames > 0:
            if p.attack_total_frames >= 40:
                return "heavy"
            if p.attack_damage >= 5:
                return "riposte"
            return player_attack_clip
        if p.parry_active:
            return "parry"
        if p.roll_frames > 0:
            return "roll"
        if p.guard_break_frames > 0:
            return "stunned"
        if p.on_ladder and abs(p.vy) > 1.0:
            return "climb"
        if p.crouching:
            return "crouch"
        if not p.on_ground:
            return "jump" if p.vy < 0 else "fall"
        if abs(p.vx) > 5.0:
            return "run"
        return "idle"

    def _swordsman_clip(s: Swordsman) -> str:
        st = s.state
        if st == SwordsmanState.DEAD:
            return "dead"
        if st == SwordsmanState.HURT:
            return "hurt"
        if st == SwordsmanState.STUNNED:
            return "stunned"
        if st == SwordsmanState.ATTACK_WINDUP:
            return "windup"
        if st == SwordsmanState.ATTACK_ACTIVE:
            return "active"
        if st == SwordsmanState.ATTACK_RECOVERY:
            return "rec"
        if st == SwordsmanState.ALERT:
            return "alert"
        if st == SwordsmanState.APPROACH:
            return "walk"
        return "idle"

    def _archer_clip(a: Archer) -> str:
        st = a.state
        if st == ArcherState.DEAD:
            return "dead"
        if st == ArcherState.HURT:
            return "hurt"
        if st == ArcherState.STUNNED:
            return "stunned"
        if st == ArcherState.AIM_WINDUP:
            return "windup"
        if st == ArcherState.RECOVERY:
            return "rec"
        if st == ArcherState.REPOSITION:
            return "walk"
        return "idle"

    def _shield_clip(sb: ShieldBearer) -> str:
        st = sb.state
        if st == ShieldBearerState.DEAD:
            return "dead"
        if st == ShieldBearerState.HURT:
            return "hurt"
        if st == ShieldBearerState.STUNNED:
            return "stunned"
        if st == ShieldBearerState.BASH_WINDUP:
            return "windup"
        if st == ShieldBearerState.BASH_ACTIVE:
            return "active"
        if st == ShieldBearerState.BASH_RECOVERY:
            return "rec"
        if st == ShieldBearerState.APPROACH:
            return "walk"
        return "idle"

    def sync_animations(dt: float) -> None:
        nonlocal world_tick
        world_tick += 1
        p_anim = get_anim(player)
        p_anim.play(_player_clip(player))
        p_anim.update(dt)
        for enemy in enemies:
            a = get_anim(enemy)
            a.play(_swordsman_clip(enemy))
            a.update(dt)
        for archer in archers:
            a = get_anim(archer)
            a.play(_archer_clip(archer))
            a.update(dt)
        for sb in shield_bearers:
            a = get_anim(sb)
            a.play(_shield_clip(sb))
            a.update(dt)
        for npc in level.npcs:
            kind = "merchant" if npc.get("type") == "merchant" else "chronicler"
            npc_anim = npc_animators.get(kind)
            if npc_anim is None:
                npc_anim = Animator(get_animations(kind), initial="idle")
                npc_animators[kind] = npc_anim
            npc_anim.play("idle")
            npc_anim.update(dt)

    def flash_entity(entity, duration: float = 0.12) -> None:
        get_anim(entity).trigger_flash(duration)

    def blit_shadow(surface: pygame.Surface, center_x: int, feet_y: int, width: int) -> None:
        w = max(8, int(width))
        sh = shadow_cache.get(w)
        if sh is None:
            sh = pygame.Surface((w, 8), pygame.SRCALPHA)
            pygame.draw.ellipse(sh, (8, 6, 14, 105), (0, 0, w, 8))
            shadow_cache[w] = sh
        surface.blit(sh, (int(center_x - w / 2), int(feet_y - 5)))

    def blit_entity(surface: pygame.Surface, entity, flip: bool, cx: int, cy: int, alpha: int = 255) -> None:
        anim = get_anim(entity)
        sx = int(round(entity.x + entity.width / 2)) - 32 - cx
        sy = int(round(entity.y + entity.height)) - 64 - cy
        anim.draw(surface, sx, sy, flip=flip, alpha=alpha)

    def init_stage(stage_id: str = "stage_01", keep_player: Player | None = None):
        lvl = Level(load_level_json(stage_id))
        if keep_player is not None:
            p = keep_player
            p.x = float(lvl.player_spawn["x"])
            p.y = float(lvl.player_spawn["y"] + lvl.tile_size - 48)
            p.vx, p.vy = 0.0, 0.0
        else:
            p = Player(
                x=float(lvl.player_spawn["x"]),
                y=float(lvl.player_spawn["y"] + lvl.tile_size - 48),
            )
        enemies = [
            Swordsman(
                x=float(s["x"]),
                y=float(s["y"] + lvl.tile_size - 48),
                facing=int(s.get("facing", -1)),
            )
            for s in lvl.spawns
            if s["type"] == "swordsman"
        ]
        archers = [
            Archer(
                x=float(s["x"]),
                y=float(s["y"] + lvl.tile_size - 48),
                facing=int(s.get("facing", -1)),
            )
            for s in lvl.spawns
            if s["type"] == "archer"
        ]
        shield_bearers = lvl.respawn_shield_bearers()
        apply_vertical_cfg((*enemies, *archers, *shield_bearers))
        arrows: list[Arrow] = []
        cam = Camera(
            viewport_w=960,
            viewport_h=540,
            level_w=lvl.width_tiles * lvl.tile_size,
            level_h=lvl.height_tiles * lvl.tile_size,
        )
        return lvl, p, enemies, archers, shield_bearers, arrows, cam

    level, player, enemies, archers, shield_bearers, arrows, camera = init_stage()
    jump_buffer = 0
    parry_buffer = 0
    shards = 0
    status_msg = "[A/D] Move | [S] Crouch | [J] Attack/Backstab | [K] Heavy/Riposte | [L] Parry | [E] Altar"

    def try_attack_or_backstab(is_heavy: bool) -> None:
        nonlocal status_msg, shards, light_combo_step, player_attack_clip
        in_shadow = level.is_in_shadow(player.x, player.y, player.width, player.height)
        for target in (*enemies, *archers, *shield_bearers):
            if target.hp > 0 and can_backstab(
                player.x,
                player.crouching,
                in_shadow,
                target,
                reach_px,
                player_y=player.y,
                melee_vertical_px=melee_vertical_px,
            ):
                if isinstance(target, ShieldBearer):
                    target.take_damage(BACKSTAB_DAMAGE, from_front=False)
                else:
                    target.take_damage(BACKSTAB_DAMAGE)
                flash_entity(target)
                shards += 20 if isinstance(target, ShieldBearer) else (15 if isinstance(target, Archer) else 10)
                loop.trigger_hitstop(6)
                camera.add_trauma(0.35)
                status_msg = "STEALTH BACKSTAB! (+15 Shards)"
                return

        if is_heavy:
            if player.start_heavy_attack():
                light_combo_step = 0
                if level.break_cracked_wall_near(player.x, player.y, player.facing, reach_px):
                    status_msg = "Cracked wall shattered!"
        else:
            if player.start_light_attack():
                light_combo_step = (light_combo_step % 3) + 1
                player_attack_clip = f"attack_{light_combo_step}"
            else:
                light_combo_step = 0
                player_attack_clip = "attack_1"

    def update(dt: float) -> None:
        nonlocal jump_buffer, parry_buffer, status_msg, shards, player_hurt_timer
        nonlocal level, player, enemies, archers, shield_bearers, arrows, camera
        if player_hurt_timer > 0.0:
            player_hurt_timer = max(0.0, player_hurt_timer - dt)
        if player.hp <= 0:
            status_msg = "GAME OVER! Press [R] to Reset | [ESC] Quit"
            sync_animations(dt)
            return
        hp_before = player.hp

        keys = pygame.key.get_pressed()
        move_dir = (1 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0) - (
            1 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0
        )
        crouching = bool(keys[pygame.K_s] or keys[pygame.K_DOWN])
        climb_dir = (1 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0) - (
            1 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0
        )
        at_ladder = level.is_ladder_at(player.x + player.width * 0.5, player.y + player.height * 0.5)
        if at_ladder and climb_dir != 0:
            player.on_ladder = True
        elif not at_ladder:
            player.on_ladder = False

        if parry_buffer > 0:
            if player.start_parry(float(cfg["parry_cooldown_sec"])):
                parry_buffer = 0
            else:
                parry_buffer -= 1

        if not (keys[pygame.K_l] or keys[pygame.K_c]) and player.parry_active:
            player.release_parry()

        jump_now = jump_buffer > 0
        if jump_buffer > 0:
            jump_buffer -= 1

        prev_x, prev_y = player.x, player.y
        player.update(
            dt,
            move_dir,
            jump_now,
            floor_y=None,
            crouching=crouching,
            level_width_px=float(level.width_tiles * level.tile_size),
            climb_dir=climb_dir,
        )
        if level.resolve_tile_collisions(player, prev_x, prev_y) > 0:
            camera.add_trauma(0.4)
            status_msg = "SPIKE TRAP! (-2 HP)"
        level.update_hazards()

        # Collect Seals
        for seal in level.seals:
            if seal["id"] not in level.collected_seals:
                if abs(player.x - seal["x"]) <= 32 and abs(player.y - seal["y"]) <= 48:
                    level.collected_seals.add(seal["id"])
                    status_msg = f"Collected Royal Seal! ({len(level.collected_seals)}/15)"

        # Player attack hits (Swordsmen + Archers + Shield-Bearers)
        if player.is_attack_active and not player.attack_hit_landed:
            for target in (*enemies, *archers, *shield_bearers):
                dx = target.x - player.x
                if (
                    dx * player.facing >= 0
                    and abs(dx) <= reach_px
                    and abs(target.y - player.y) <= melee_vertical_px
                    and target.hp > 0
                ):
                    player.attack_hit_landed = True
                    if isinstance(target, ShieldBearer):
                        from_front = (player.x - target.x) * target.facing >= 0
                        is_heavy = player.attack_damage >= 4
                        is_jump = not player.on_ground
                        if target.take_damage(
                            player.attack_damage,
                            from_front=from_front,
                            is_heavy=is_heavy,
                            is_jump_attack=is_jump,
                        ):
                            flash_entity(target)
                            if target.hp == 0:
                                shards += 20
                        else:
                            status_msg = "CLANG! Blocked by Shield!"
                    else:
                        target.take_damage(player.attack_damage)
                        flash_entity(target)
                        if target.hp == 0:
                            shards += 15 if isinstance(target, Archer) else 10
                    loop.trigger_hitstop(4)
                    camera.add_trauma(0.2)
                    break

        # Enemy updates & hits
        in_shadow = level.is_in_shadow(player.x, player.y, player.width, player.height)
        for enemy in enemies:
            if enemy.update(dt, player.x, player_y=player.y, in_shadow=in_shadow):
                if player.parry_active:
                    res = resolve_incoming_hit(
                        raw_damage=enemy.attack_damage,
                        parry_active=True,
                        parry_frame=player.parry_frame,
                        player_stamina=player.stamina,
                    )
                    player.hp = max(0, player.hp - res.damage_to_player)
                    player.stamina = max(0.0, player.stamina - res.stamina_cost)
                    loop.trigger_hitstop(res.hitstop_frames)
                    if res.outcome == ParryOutcome.PERFECT_PARRY:
                        enemy.stun(res.attacker_stun_frames)
                        player.riposte_window_frames = int(cfg["riposte_window_frames"])
                        camera.add_trauma(0.4)
                        status_msg = "PERFECT PARRY! Press [K] for Riposte!"
                    elif res.outcome == ParryOutcome.STANDARD_PARRY:
                        enemy.stun(res.attacker_stun_frames)
                        status_msg = "STANDARD PARRY (-10 Stamina)"
                    else:
                        apply_parry_outcome(player, res, cfg)
                        if res.outcome == ParryOutcome.GUARD_BREAK:
                            status_msg = "GUARD BREAK!"
                        elif res.outcome == ParryOutcome.GUARD_BLOCK:
                            status_msg = "GUARD BLOCK (-20 Stamina)"
                elif player.invuln_frames == 0 and not player.is_roll_invulnerable:
                    player.hp = max(0, player.hp - enemy.attack_damage)
                    player.invuln_frames = int(cfg["invuln_frames"])
                    loop.trigger_hitstop(4)
                    camera.add_trauma(0.35)
                    status_msg = f"HIT! (-{enemy.attack_damage} HP)"

        # Archer updates & Arrow projectiles
        for archer in archers:
            prev_ax, prev_ay = archer.x, archer.y
            fired = archer.update(
                dt,
                player.x,
                player_y=player.y,
                in_shadow=in_shadow,
                player_crouching=player.crouching,
            )
            level.resolve_tile_collisions(archer, prev_ax, prev_ay)
            # Stop at ledges (tiles 1, 2, 5, 7 count as ground)
            foot_x = archer.x + (archer.width if archer.x > prev_ax else 0)
            if not level.is_ground_at(foot_x, archer.y + archer.height + 4):
                archer.x = prev_ax
            if fired is not None:
                arrows.append(fired)

        for arrow in arrows:
            arrow.update(dt)
            if not arrow.active:
                continue
            if level.is_solid_at(arrow.x, arrow.y):
                arrow.active = False
                continue
            if not arrow.reflected:
                if abs(arrow.x - player.x) <= 24 and abs(arrow.y - (player.y + 20)) <= 24:
                    if player.parry_active:
                        res = resolve_incoming_hit(
                            raw_damage=arrow.damage,
                            parry_active=True,
                            parry_frame=player.parry_frame,
                            player_stamina=player.stamina,
                        )
                        player.stamina = max(0.0, player.stamina - res.stamina_cost)
                        loop.trigger_hitstop(res.hitstop_frames)
                        if res.outcome in (ParryOutcome.PERFECT_PARRY, ParryOutcome.STANDARD_PARRY):
                            arrow.reflect()
                            status_msg = "ARROW DEFLECTED!"
                        else:
                            player.hp = max(0, player.hp - res.damage_to_player)
                            arrow.active = False
                            apply_parry_outcome(player, res, cfg)
                            if res.outcome == ParryOutcome.GUARD_BREAK:
                                status_msg = "GUARD BREAK!"
                            elif res.outcome == ParryOutcome.GUARD_BLOCK:
                                status_msg = "ARROW BLOCKED (-20 Stamina)"
                    elif player.invuln_frames == 0 and not player.is_roll_invulnerable:
                        player.hp = max(0, player.hp - arrow.damage)
                        player.invuln_frames = int(cfg["invuln_frames"])
                        arrow.active = False
                        status_msg = f"ARROW HIT! (-{arrow.damage} HP)"
            else:
                for target in (*enemies, *archers):
                    if (
                        getattr(target, "hp", 0) > 0
                        and abs(arrow.x - target.x) <= 24
                        and abs(arrow.y - target.y) <= melee_vertical_px
                    ):
                        target.take_damage(arrow.damage)
                        flash_entity(target)
                        if target.hp == 0:
                            shards += 15 if isinstance(target, Archer) else 10
                        arrow.active = False
                        break

        # Shield-Bearer updates & hits
        for sb in shield_bearers:
            if sb.update(dt, player.x, player_y=player.y):
                if player.parry_active:
                    res = resolve_incoming_hit(
                        raw_damage=sb.attack_damage,
                        parry_active=True,
                        parry_frame=player.parry_frame,
                        player_stamina=player.stamina,
                    )
                    player.hp = max(0, player.hp - res.damage_to_player)
                    player.stamina = max(0.0, player.stamina - res.stamina_cost)
                    loop.trigger_hitstop(res.hitstop_frames)
                    if res.outcome in (ParryOutcome.PERFECT_PARRY, ParryOutcome.STANDARD_PARRY):
                        sb.stun(res.attacker_stun_frames)
                        if res.outcome == ParryOutcome.PERFECT_PARRY:
                            player.riposte_window_frames = int(cfg["riposte_window_frames"])
                            status_msg = "PERFECT PARRY! Press [K] for Riposte!"
                    else:
                        apply_parry_outcome(player, res, cfg)
                        if res.outcome == ParryOutcome.GUARD_BREAK:
                            status_msg = "GUARD BREAK!"
                        elif res.outcome == ParryOutcome.GUARD_BLOCK:
                            status_msg = "GUARD BLOCK (-20 Stamina)"
                elif player.invuln_frames == 0 and not player.is_roll_invulnerable:
                    player.hp = max(0, player.hp - sb.attack_damage)
                    player.invuln_frames = int(cfg["invuln_frames"])
                    loop.trigger_hitstop(4)
                    status_msg = f"SHIELD BASH! (-{sb.attack_damage} HP)"

        # Stage Transition (D door)
        for tr in level.transitions:
            if abs(player.x - tr["x"]) <= 24 and abs(player.y - tr["y"]) <= 48:
                target = tr.get("next_stage") or level.next_stage
                if target and level_exists(target):
                    saved_seals = set(level.collected_seals)
                    level, player, enemies, archers, shield_bearers, arrows, camera = init_stage(target, keep_player=player)
                    level.collected_seals = saved_seals
                    status_msg = f"Entered {level.name}!"
                    return
                status_msg = "To be continued..."

        if player.hp < hp_before:
            player_hurt_timer = 0.2
            flash_entity(player, 0.14)
        sync_animations(dt)
        camera.update(dt, player.x, player.y, player.facing)

    def render() -> None:
        screen.fill((22, 18, 28))
        cx, cy = camera.get_offset()
        ts = level.tile_size

        # Draw tile sprites
        for ty in range(level.height_tiles):
            for tx in range(level.width_tiles):
                t = level.tiles[ty][tx]
                if t == 0:
                    continue
                rx, ry = tx * ts - cx, ty * ts - cy
                if rx + ts < 0 or rx > 960:
                    continue
                tile_spr = get_tile_sprite(t)
                if tile_spr is not None:
                    screen.blit(tile_spr, (rx, ry))
                else:
                    pygame.draw.rect(screen, (80, 80, 80), (rx, ry, ts, ts))

        # Shadow zones
        for z in level.shadow_zones:
            s_surf = pygame.Surface((int(z.w), int(z.h)), pygame.SRCALPHA)
            s_surf.fill((20, 10, 45, 110))
            screen.blit(s_surf, (int(z.x - cx), int(z.y - cy)))

        # Animated Altars & Seals
        altar_frames = get_prop_animations("altar")["idle"].frames
        altar_frame = altar_frames[(world_tick // 8) % len(altar_frames)]
        for altar in level.altars:
            screen.blit(altar_frame, (int(altar["x"] - 4 - cx), int(altar["y"] - 16 - cy)))
        seal_frames = get_prop_animations("seal")["idle"].frames
        for idx, seal in enumerate(level.seals):
            if seal["id"] not in level.collected_seals:
                sf = seal_frames[(world_tick // 6 + idx * 2) % len(seal_frames)]
                screen.blit(sf, (int(seal["x"] + 4 - cx), int(seal["y"] + 4 - cy)))

        # NPCs
        for npc in level.npcs:
            kind = "merchant" if npc.get("type") == "merchant" else "chronicler"
            npc_anim = npc_animators.get(kind)
            if npc_anim is not None:
                nx = int(npc["x"] + 16) - 32 - cx
                ny = int(npc["y"] + ts) - 64 - cy
                blit_shadow(screen, int(npc["x"] + 16) - cx, int(npc["y"] + ts) - cy, 30)
                npc_anim.draw(screen, nx, ny, flip=False)

        # Enemies (swordsmen, shield-bearers) with shadows
        for enemy in enemies:
            blit_shadow(screen, int(enemy.x + enemy.width / 2) - cx, int(enemy.y + enemy.height) - cy, enemy.width + 4)
            blit_entity(screen, enemy, enemy.facing < 0, cx, cy)
        for sb in shield_bearers:
            blit_shadow(screen, int(sb.x + sb.width / 2) - cx, int(sb.y + sb.height) - cy, sb.width + 4)
            blit_entity(screen, sb, sb.facing < 0, cx, cy)

        # Archers
        for archer in archers:
            blit_shadow(screen, int(archer.x + archer.width / 2) - cx, int(archer.y + archer.height) - cy, archer.width + 4)
            blit_entity(screen, archer, archer.facing < 0, cx, cy)

        # Player (blinks while invulnerable)
        p_alpha = 255
        if player.invuln_frames > 0 and player.hp > 0 and (player.invuln_frames // 4) % 2 == 0:
            p_alpha = 120
        blit_shadow(screen, int(player.x + player.width / 2) - cx, int(player.y + player.height) - cy, player.width + 2)
        blit_entity(screen, player, player.facing < 0, cx, cy, alpha=p_alpha)

        # Arrows
        for arrow in arrows:
            if arrow.active:
                spr = get_arrow_surface(arrow.reflected)
                if arrow.vx < 0:
                    spr = pygame.transform.flip(spr, True, False)
                screen.blit(spr, (int(arrow.x + 6 - 8 - cx), int(arrow.y + 2 - 4 - cy)))

        in_shadow = level.is_in_shadow(player.x, player.y, player.width, player.height)
        hud.render(screen, player.hp, player.max_hp, player.stamina, player.max_stamina, shards, len(level.collected_seals), in_shadow)
        msg = font.render(status_msg, True, (255, 220, 120))
        screen.blit(msg, (20, 512))
        pygame.display.flip()

    running = True
    while running:
        elapsed = clock.tick(60) / 1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_r:
                    if level.active_altar_id is not None:
                        enemies = level.respawn_at_altar(player)
                        archers = level.respawn_archers()
                        shield_bearers = level.respawn_shield_bearers()
                        apply_vertical_cfg((*enemies, *archers, *shield_bearers))
                        arrows.clear()
                        status_msg = "Respawned at Hourglass Altar!"
                    else:
                        saved_seals = set(level.collected_seals)
                        level, player, enemies, archers, shield_bearers, arrows, camera = init_stage(level.id)
                        level.collected_seals = saved_seals
                        status_msg = f"{level.name} Reset!"
                elif event.key in (pygame.K_SPACE, pygame.K_w, pygame.K_UP):
                    jump_buffer = int(cfg["jump_buffer_frames"])
                elif event.key in (pygame.K_l, pygame.K_c):
                    parry_buffer = int(cfg["parry_buffer_frames"])
                elif event.key in (pygame.K_j, pygame.K_z):
                    try_attack_or_backstab(is_heavy=False)
                elif event.key in (pygame.K_k, pygame.K_x):
                    try_attack_or_backstab(is_heavy=True)
                elif event.key == pygame.K_LSHIFT:
                    player.start_roll()
                elif event.key == pygame.K_e:
                    altar = level.get_nearby_altar(player.x, player.y)
                    if altar and level.activate_altar(altar["id"], player):
                        status_msg = "Hourglass Altar Activated! HP & Stamina Restored."
                    elif level.get_nearby_merchant(player.x, player.y):
                        bought, shards = level.buy_health_vial(player, shards)
                        status_msg = (
                            "Bought Health Vial! (+3 HP, -30 Shards)"
                            if bought
                            else "Need 30 Shards (or HP already full)!"
                        )
            elif event.type == pygame.KEYUP:
                if event.key in (pygame.K_SPACE, pygame.K_w, pygame.K_UP):
                    player.release_jump()

        loop.step(elapsed, update, render)

    pygame.quit()


if __name__ == "__main__":
    run_m2_stage_01()
