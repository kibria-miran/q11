"""Procedural 64x64 placeholder sprite sheets (GDD 6.2 fallback art).

Every character sheet follows the GDD frame counts and is rendered as crisp
pixel-art on 64x64 SRCALPHA surfaces.  If PNG frames exist under
`assets/sprites/<kind>/<clip>_NN.png` they are loaded instead, so hand-drawn
art can be dropped in later without touching code.
"""

from __future__ import annotations

import math
from pathlib import Path

import pygame

from systems.animator import Animation

_ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "sprites"
_sheet_cache: dict[str, dict[str, Animation]] = {}
_tile_cache: dict[int, pygame.Surface] = {}
_prop_cache: dict[str, dict[str, Animation]] = {}

# ---------------------------------------------------------------------------
# Palettes & rig styles
# ---------------------------------------------------------------------------

PLAYER_PAL = dict(
    skin=(238, 190, 146), hair=(38, 28, 34),
    tunic=(30, 140, 170), tunic_dark=(19, 90, 116), trim=(246, 205, 88),
    pants=(28, 38, 64), boots=(72, 46, 38), sash=(206, 62, 72),
    weapon=(222, 234, 242), hilt=(242, 196, 84), cape=(24, 108, 136),
)
SWORDSMAN_PAL = dict(
    skin=(226, 176, 132), hair=(60, 35, 30),
    tunic=(186, 52, 56), tunic_dark=(126, 30, 38), trim=(228, 174, 82),
    pants=(72, 32, 40), boots=(56, 36, 32), sash=(226, 168, 70),
    weapon=(208, 216, 226), hilt=(224, 172, 72), helmet=(202, 150, 68),
    helmet_dark=(136, 96, 42), cape=(126, 30, 38),
)
ARCHER_PAL = dict(
    skin=(232, 186, 144), hair=(48, 32, 28),
    tunic=(52, 136, 78), tunic_dark=(32, 90, 52), trim=(198, 162, 86),
    pants=(74, 56, 40), boots=(58, 42, 32), sash=(176, 128, 64),
    weapon=(198, 162, 100), hilt=(120, 80, 50), hood=(44, 116, 68),
    hood_dark=(28, 82, 48), cape=(32, 90, 52),
)
SHIELD_PAL = dict(
    skin=(214, 158, 112), hair=(52, 38, 34),
    tunic=(190, 104, 44), tunic_dark=(130, 66, 26), trim=(240, 192, 86),
    pants=(58, 50, 54), boots=(48, 38, 36), sash=(108, 58, 30),
    weapon=(196, 200, 210), hilt=(212, 162, 74), helmet=(176, 132, 64),
    helmet_dark=(112, 84, 42), shield=(146, 150, 162), shield_dark=(86, 90, 104),
    shield_boss=(242, 200, 90), cape=(130, 66, 26),
)
WARDEN_PAL = dict(
    skin=(168, 154, 144), hair=(30, 32, 40),
    tunic=(74, 82, 98), tunic_dark=(44, 50, 64), trim=(230, 184, 66),
    pants=(42, 46, 58), boots=(32, 34, 42), sash=(152, 44, 48),
    weapon=(156, 162, 174), hilt=(182, 138, 58), helmet=(96, 102, 118),
    helmet_dark=(52, 56, 68), cape=(70, 26, 32),
)
MERCHANT_PAL = dict(
    skin=(228, 182, 138), hair=(50, 36, 32),
    tunic=(122, 72, 158), tunic_dark=(82, 46, 112), trim=(246, 204, 92),
    pants=(60, 42, 70), boots=(50, 36, 42), sash=(238, 192, 80),
    helmet=(150, 96, 186), helmet_dark=(96, 58, 128), weapon=(160, 120, 70),
    hilt=(220, 180, 80), cape=(82, 46, 112),
)
CHRONICLER_PAL = dict(
    skin=(226, 186, 148), hair=(190, 186, 178),
    tunic=(124, 102, 74), tunic_dark=(86, 70, 50), trim=(206, 178, 118),
    pants=(70, 58, 46), boots=(52, 42, 34), sash=(176, 142, 86),
    hood=(112, 92, 66), hood_dark=(78, 62, 44), weapon=(160, 128, 82),
    hilt=(206, 178, 118), cape=(86, 70, 50),
)

STYLES = {
    "player": dict(half_w=5, torso_len=15, leg_len=17, limb_w=4, arm_len=12,
                   head_r=5, headgear="hair", weapon="shamshir", cape=True),
    "swordsman": dict(half_w=6, torso_len=15, leg_len=17, limb_w=4, arm_len=12,
                      head_r=5, headgear="turban", weapon="scimitar", cape=False),
    "archer": dict(half_w=5, torso_len=15, leg_len=17, limb_w=4, arm_len=12,
                   head_r=5, headgear="hood", weapon="bow", cape=False),
    "shield_bearer": dict(half_w=8, torso_len=17, leg_len=17, limb_w=5, arm_len=13,
                          head_r=5, headgear="helmet", weapon="none", shield=True),
    "iron_warden": dict(half_w=10, torso_len=21, leg_len=19, limb_w=6, arm_len=16,
                        head_r=6, headgear="horned", weapon="hammer", cape=True),
    "merchant": dict(half_w=6, torso_len=24, leg_len=8, limb_w=5, arm_len=12,
                     head_r=5, headgear="turban", weapon="none", cape=False),
    "chronicler": dict(half_w=6, torso_len=24, leg_len=8, limb_w=5, arm_len=12,
                       head_r=5, headgear="hood", weapon="staff", cape=False),
}

# ---------------------------------------------------------------------------
# Low-level drawing helpers
# ---------------------------------------------------------------------------


def _surf(w: int = 64, h: int = 64) -> pygame.Surface:
    return pygame.Surface((w, h), pygame.SRCALPHA)


def _pt(x: float, y: float, angle_deg: float, length: float) -> tuple[float, float]:
    rad = math.radians(angle_deg)
    return x + math.cos(rad) * length, y + math.sin(rad) * length


def _line(surf: pygame.Surface, color, p0, p1, width: int) -> None:
    pygame.draw.line(surf, color, (int(round(p0[0])), int(round(p0[1]))),
                     (int(round(p1[0])), int(round(p1[1]))), max(1, int(width)))


def _rect(surf: pygame.Surface, color, x, y, w, h) -> None:
    pygame.draw.rect(surf, color, (int(round(x)), int(round(y)), int(round(w)), int(round(h))))


def _circle(surf: pygame.Surface, color, x, y, r) -> None:
    pygame.draw.circle(surf, color, (int(round(x)), int(round(y))), int(round(r)))


def _draw_slash(surf: pygame.Surface, sx, sy, radius, a0, a1, color, alpha=200) -> None:
    """Draw a crescent weapon-trail arc on a temporary overlay."""
    overlay = _surf(surf.get_width(), surf.get_height())
    steps = 9
    outer: list[tuple[float, float]] = []
    inner: list[tuple[float, float]] = []
    for i in range(steps + 1):
        t = i / steps
        ang = math.radians(a0 + (a1 - a0) * t)
        thickness = max(1.5, radius * 0.32 * math.sin(math.pi * t))
        outer.append((sx + math.cos(ang) * radius, sy + math.sin(ang) * radius))
        inner.append((sx + math.cos(ang) * (radius - thickness),
                      sy + math.sin(ang) * (radius - thickness)))
    pts = [(int(x), int(y)) for x, y in outer + list(reversed(inner))]
    pygame.draw.polygon(overlay, (*color, alpha), pts)
    bright = (min(255, color[0] + 30), min(255, color[1] + 30), min(255, color[2] + 30), min(255, alpha))
    if len(outer) >= 2:
        pygame.draw.lines(overlay, bright, False,
                          [(int(x), int(y)) for x, y in outer], 2)
    surf.blit(overlay, (0, 0))


def _draw_glint(surf: pygame.Surface, x: float, y: float, color=(255, 250, 210)) -> None:
    x, y = int(x), int(y)
    _rect(surf, color, x - 4, y, 9, 1)
    _rect(surf, color, x, y - 4, 1, 9)
    _rect(surf, (255, 255, 255), x - 1, y - 1, 3, 3)


def _draw_mark(surf: pygame.Surface, x: float, y: float, color=(255, 226, 92)) -> None:
    """Small exclamation alert marker above a guard's head."""
    _rect(surf, color, x, y, 3, 7)
    _rect(surf, color, x, y + 9, 3, 3)


# ---------------------------------------------------------------------------
# Character rig
# ---------------------------------------------------------------------------


def _draw_weapon(surf, pal, style, hand, angle, pose) -> None:
    weapon = style["weapon"]
    hx, hy = hand
    if weapon in ("shamshir", "scimitar"):
        length = 18 if weapon == "shamshir" else 17
        blade = pal["weapon"]
        # Slight curve makes the curved shamshir silhouette readable.
        mid = _pt(hx, hy, angle + 7, length * 0.55)
        tip = _pt(hx, hy, angle + 2, length)
        _line(surf, blade, (hx, hy), mid, 3)
        _line(surf, blade, mid, tip, 2)
        dark = (max(0, blade[0] - 70), max(0, blade[1] - 70), max(0, blade[2] - 70))
        _line(surf, dark, (hx, hy + 1), mid, 1)
        # Guard + pommel
        guard0 = _pt(hx, hy, angle + 90, 3)
        guard1 = _pt(hx, hy, angle - 90, 3)
        _line(surf, pal["hilt"], guard0, guard1, 2)
        pommel = _pt(hx, hy, angle + 180, 3)
        _circle(surf, pal["hilt"], pommel[0], pommel[1], 1.5)
    elif weapon == "bow":
        bow_draw = float(pose.get("bow_draw", 0.0))
        curve = 7
        top = (hx + 1, hy - 12)
        bottom = (hx + 1, hy + 12)
        pts = []
        for i in range(9):
            t = -1 + 2 * i / 8
            pts.append((hx + 1 + (1 - t * t) * curve, hy + t * 12))
        for p0, p1 in zip(pts, pts[1:]):
            _line(surf, pal["weapon"], p0, p1, 2)
        apex = (hx - 2 - bow_draw * 8, hy)
        _line(surf, (238, 236, 226), top, apex, 1)
        _line(surf, (238, 236, 226), apex, bottom, 1)
        if bow_draw > 0.05:
            _line(surf, pal["hilt"], apex, (hx + 15, hy), 1)
            _circle(surf, pal["weapon"], hx + 16, hy, 1.5)
            # fletching
            _rect(surf, pal["sash"], apex[0] - 3, hy - 2, 3, 4)
        # grip wrap
        _rect(surf, pal["hilt"], hx - 1, hy - 3, 4, 6)
    elif weapon == "hammer":
        length = 25
        tip = _pt(hx, hy, angle, length)
        _line(surf, pal["hilt"], (hx, hy), tip, 4)
        # Big perpendicular head
        h0 = _pt(tip[0], tip[1], angle + 90, 8)
        h1 = _pt(tip[0], tip[1], angle - 90, 8)
        _line(surf, pal["weapon"], h0, h1, 9)
        _line(surf, pal["helmet_dark"], h0, h1, 5)
        _circle(surf, pal["trim"], tip[0], tip[1], 3)
    elif weapon == "staff":
        length = 26
        tip = _pt(hx, hy, angle, length)
        _line(surf, pal["hilt"], (hx, hy), tip, 3)
        _circle(surf, pal["trim"], tip[0], tip[1], 3)
        _circle(surf, (255, 240, 190), tip[0], tip[1], 1.5)


def _draw_head(surf, pal, style, hx, hy, pose) -> None:
    r = style["head_r"]
    gear = style["headgear"]
    skin = pal["skin"]
    # Neck
    _rect(surf, pal.get("skin_dark", skin), hx - 2, hy + r - 2, 4, 4)

    if gear == "hood":
        hood = pal.get("hood", pal["tunic"])
        hood_d = pal.get("hood_dark", pal["tunic_dark"])
        pygame.draw.ellipse(
            surf, hood,
            (int(hx - r - 3), int(hy - r - 3), int(2 * r + 6), int(2 * r + 6)),
        )
        _circle(surf, skin, hx + 1, hy + 1, r - 1)
        # Face opening shading
        _rect(surf, hood_d, hx - 2, hy - r, 5, 3)
        _rect(surf, (26, 22, 24), hx + 3, hy, 2, 2)  # eye
        return

    _circle(surf, skin, hx, hy, r)
    # Eyes/brow shadow (facing right)
    _rect(surf, (32, 26, 28), hx + 2, hy, 2, 2)
    _rect(surf, pal.get("skin_dark", skin), hx - 3, hy + 2, 2, 1)

    if gear == "hair":
        _rect(surf, pal["hair"], hx - r, hy - r, 2 * r, 4)
        _rect(surf, pal["hair"], hx - r, hy - r + 4, 3, 4)
        _rect(surf, pal["hair"], hx - r + 1, hy - r - 1, 2 * r - 2, 2)
        # Gold circlet
        _rect(surf, pal["trim"], hx - r + 1, hy - r + 2, 2 * r - 2, 2)
        _rect(surf, pal["trim"], hx + r - 3, hy - r, 2, 3)
    elif gear == "turban":
        col = pal.get("helmet", pal["trim"])
        dark = pal.get("helmet_dark", pal["tunic_dark"])
        pygame.draw.ellipse(surf, col, (int(hx - r - 2), int(hy - r - 3),
                                        int(2 * r + 5), int(r + 4)))
        _rect(surf, dark, hx - r - 1, hy - 2, 2 * r + 3, 2)
        _rect(surf, pal["trim"], hx + r - 2, hy - r - 1, 2, 3)
    elif gear in ("helmet", "horned"):
        col = pal.get("helmet", (150, 150, 160))
        dark = pal.get("helmet_dark", (90, 90, 100))
        _rect(surf, col, hx - r - 1, hy - r - 1, 2 * r + 2, r + 1)
        _rect(surf, col, hx - r - 1, hy - r - 2, 2 * r - 1, 3)
        _rect(surf, dark, hx + 1, hy - r, 2, r + 2)  # nose guard
        _rect(surf, pal["trim"], hx - r - 1, hy - 2, 2 * r + 2, 2)
        if gear == "horned":
            horn = pal["trim"]
            pygame.draw.polygon(surf, horn, [
                (hx - r, hy - r - 1), (hx - r - 5, hy - r - 7),
                (hx - r - 3, hy - r - 1),
            ])
            pygame.draw.polygon(surf, horn, [
                (hx + r, hy - r - 1), (hx + r + 5, hy - r - 7),
                (hx + r + 3, hy - r - 1),
            ])
            _rect(surf, (255, 190, 90), hx + 2, hy, 2, 2)  # glowing eye


def _draw_dead_pose(surf, pal, style, t: float) -> None:
    if t <= 0.5:
        k = t / 0.5
        _draw_character(surf, pal, style, dict(
            crouch=int(2 + 8 * k), lean=int(-3 * k), bob=0,
            stride=-0.3, front_arm=95 + 30 * k, back_arm=110 - 20 * k,
            weapon_angle=70 + 25 * k, head_dx=-1,
        ))
        return
    # Lying collapsed corpse on the ground.
    p = (t - 0.5) / 0.5
    y = 55
    # Legs
    _line(surf, pal["pants"], (39, y + 1), (53, y + 3), style["limb_w"])
    _line(surf, pal["pants"], (39, y + 3), (51, y + 5), style["limb_w"] - 1)
    _rect(surf, pal["boots"], 53, y + 1, 5, 4)
    # Torso
    _rect(surf, pal["tunic"], 23, y - 3, 17, 10)
    _rect(surf, pal["tunic_dark"], 23, y + 4, 17, 3)
    _rect(surf, pal["sash"], 30, y - 3, 3, 10)
    _rect(surf, pal["trim"], 38, y - 3, 2, 10)
    # Head
    hx, hy = 17 - int(p * 1), y - 2
    _circle(surf, pal["skin"], hx, hy, style["head_r"])
    _rect(surf, pal["hair"] if style["headgear"] == "hair" else pal.get("helmet", pal["hair"]),
          hx - 5, hy - 5, 8, 4)
    if style["headgear"] == "hood":
        _circle(surf, pal.get("hood", pal["tunic"]), hx - 1, hy - 1, style["head_r"] + 1)
        _circle(surf, pal["skin"], hx + 2, hy + 1, style["head_r"] - 2)
    # Dropped weapon
    wcol = pal["weapon"]
    _line(surf, wcol, (44, y + 8), (58, y + 7), 2)
    _line(surf, pal["hilt"], (41, y + 8), (45, y + 9), 2)
    if style.get("shield"):
        _rect(surf, pal["shield_dark"], 30, y + 6, 14, 5)
        _rect(surf, pal["shield"], 31, y + 6, 12, 3)
        _circle(surf, pal["shield_boss"], 37, y + 8, 2)


def _draw_roll_pose(surf, pal, style, t: float) -> None:
    angle = t * 2 * math.pi
    cx, cy, r = 31.0, 45.0, 12.0
    # Motion streaks behind the rolling prince
    for i, (off, col) in enumerate(((8, pal["tunic_dark"]), (4, pal["cape"]))):
        _rect(surf, col, cx - r - off - 4, cy - 4 + i * 5, 7, 2)
    _circle(surf, pal["tunic"], cx, cy, r)
    _circle(surf, pal["tunic_dark"], cx - 2, cy + 2, r - 3)
    _circle(surf, pal["tunic"], cx + 1, cy - 1, r - 3)
    # Swirling sash stripe
    stripe_x = cx + math.cos(angle) * (r - 3)
    stripe_y = cy + math.sin(angle) * (r - 3)
    _circle(surf, pal["sash"], stripe_x, stripe_y, 3)
    # Tucked head
    hx = cx + math.cos(angle + 2.3) * 6.5
    hy = cy + math.sin(angle + 2.3) * 6.5
    _circle(surf, pal["skin"], hx, hy, 4)
    _circle(surf, pal["hair"], hx - 1, hy - 1.5, 3)
    # Curved blade wrapped around the body
    bx = cx + math.cos(angle - 0.9) * (r - 1)
    by = cy + math.sin(angle - 0.9) * (r - 1)
    tx = cx + math.cos(angle - 0.9 + 1.5) * (r + 3)
    ty = cy + math.sin(angle - 0.9 + 1.5) * (r + 3)
    _line(surf, pal["weapon"], (bx, by), (tx, ty), 2)
    _circle(surf, pal["skin"], cx + math.cos(angle + 0.7) * 7, cy + math.sin(angle + 0.7) * 7, 2)


def _draw_character(surf: pygame.Surface, pal: dict, style: dict, pose: dict) -> None:
    if pose.get("roll") is not None:
        _draw_roll_pose(surf, pal, style, pose["roll"])
        return
    if pose.get("dead_t") is not None:
        _draw_dead_pose(surf, pal, style, pose["dead_t"])
        return

    lean = pose.get("lean", 0)
    bob = pose.get("bob", 0)
    crouch = pose.get("crouch", 0)
    stride = pose.get("stride", 0.0)
    cx = 32 + lean
    feet_y = 62
    leg_len = style["leg_len"] - crouch * 0.6
    torso_len = style["torso_len"] - crouch * 0.4
    hip_y = feet_y - leg_len + bob * 0.5
    shoulder_y = hip_y - torso_len - bob * 0.5
    half_w = style["half_w"]
    limb_w = style["limb_w"]

    # Feet (optional explicit pixel offsets for jump/fall poses)
    ff = pose.get("front_foot")
    bf = pose.get("back_foot")
    if ff is not None:
        front_foot = (cx + ff[0], feet_y + ff[1])
    else:
        front_foot = (cx + 3 + stride * 7, feet_y - (2 if stride > 0.55 else 0))
    if bf is not None:
        back_foot = (cx + bf[0], feet_y + bf[1])
    else:
        back_foot = (cx - 2 - stride * 7, feet_y - (2 if stride < -0.55 else 0))

    # Back leg
    _line(surf, pal["pants"], (cx - 1, hip_y), back_foot, limb_w)
    _rect(surf, pal["boots"], back_foot[0] - 3, back_foot[1] - 3, limb_w + 3, 3)
    # Front leg
    _line(surf, pal["pants"], (cx + 2, hip_y), front_foot, limb_w)
    _rect(surf, pal["boots"], front_foot[0] - 2, front_foot[1] - 3, limb_w + 3, 3)

    # Cape / scarf behind torso
    if style.get("cape"):
        cape_off = pose.get("cape", 0) * 2.0
        cape_col = pal.get("cape", pal["tunic_dark"])
        top = (cx - half_w + 1, shoulder_y + 2)
        sway = 3 + cape_off
        pts = [
            top,
            (cx - half_w - 6 + cape_off, shoulder_y + 5 + sway),
            (cx - half_w - 4 + cape_off, shoulder_y + 13 + sway),
            (cx - half_w + 2, hip_y - 1),
        ]
        pygame.draw.polygon(surf, cape_col, [(int(x), int(y)) for x, y in pts])

    # Back arm
    back_ang = pose.get("back_arm", 100)
    back_sh = (cx - half_w + 2, shoulder_y + 3)
    back_hand = _pt(back_sh[0], back_sh[1], back_ang, style["arm_len"] - 1)
    _line(surf, pal["tunic_dark"], back_sh, back_hand, limb_w - 1)
    _circle(surf, pal["skin"], back_hand[0], back_hand[1], 2)

    # Torso
    torso_pts = [
        (cx - half_w, shoulder_y),
        (cx + half_w, shoulder_y),
        (cx + half_w + 1, hip_y),
        (cx - half_w - 1, hip_y),
    ]
    pygame.draw.polygon(surf, pal["tunic"], [(int(x), int(y)) for x, y in torso_pts])
    # Shaded back edge + trim
    pygame.draw.polygon(surf, pal["tunic_dark"], [
        (int(cx - half_w), int(shoulder_y)),
        (int(cx - half_w + 3), int(shoulder_y)),
        (int(cx - half_w + 2), int(hip_y)),
        (int(cx - half_w - 1), int(hip_y)),
    ])
    _rect(surf, pal["trim"], cx + half_w - 1, shoulder_y + 1, 2, max(2, torso_len - 4))
    # Diagonal sash + belt
    _line(surf, pal["sash"], (cx - half_w + 1, shoulder_y + 2),
          (cx + half_w - 1, hip_y - 2), 2)
    _rect(surf, pal["sash"], cx - half_w - 1, hip_y - 4, 2 * half_w + 2, 3)

    # Sheathed blade on back while climbing
    if pose.get("sheathed"):
        _line(surf, pal["weapon"], (cx - half_w - 3, shoulder_y + 4),
              (cx + half_w - 1, hip_y - 1), 2)
        _circle(surf, pal["hilt"], cx - half_w - 3, shoulder_y + 4, 2)

    # Head
    head_r = style["head_r"]
    hx = cx + pose.get("head_dx", 0)
    hy = shoulder_y - head_r + 1 + pose.get("head_dy", 0)
    _draw_head(surf, pal, style, hx, hy, pose)

    # Front arm
    front_ang = pose.get("front_arm", 80)
    front_sh = (cx + half_w - 2, shoulder_y + 3)
    front_hand = _pt(front_sh[0], front_sh[1], front_ang, style["arm_len"])
    _line(surf, pal["tunic"], front_sh, front_hand, limb_w)
    _circle(surf, pal["skin"], front_hand[0], front_hand[1], 2)

    # Weapon
    if not pose.get("sheathed"):
        _draw_weapon(surf, pal, style, front_hand, pose.get("weapon_angle", 45), pose)

    # Tower shield on front arm
    if style.get("shield"):
        sx = cx + half_w - 3 + pose.get("shield_x", 0)
        sy = shoulder_y + pose.get("shield_y", 0)
        w, h = 12, 24
        _rect(surf, pal["shield_dark"], sx - 1, sy - 1, w + 2, h + 2)
        _rect(surf, pal["shield"], sx, sy, w, h)
        _rect(surf, pal["shield_dark"], sx + 3, sy + 2, 2, h - 4)
        _rect(surf, pal["trim"], sx, sy, w, 2)
        _rect(surf, pal["trim"], sx, sy + h - 2, w, 2)
        _circle(surf, pal["shield_boss"], sx + w // 2, sy + h // 2, 3)
        _rect(surf, pal["trim"], sx + w - 3, sy + 4, 2, 2)
        _rect(surf, pal["trim"], sx + w - 3, sy + h - 6, 2, 2)

    # Slash trails, glints, alert marks and impact lines
    slash = pose.get("slash")
    if slash:
        _draw_slash(surf, slash[0], slash[1], slash[2], slash[3], slash[4],
                    slash[5], slash[6] if len(slash) > 6 else 200)
    glint = pose.get("glint")
    if glint:
        _draw_glint(surf, glint[0], glint[1], glint[2] if len(glint) > 2 else (255, 250, 210))
    mark = pose.get("mark")
    if mark:
        _draw_mark(surf, mark[0], mark[1], mark[2] if len(mark) > 2 else (255, 226, 92))
    if pose.get("impact"):
        for dx, dy in ((-12, -2), (-7, -6), (7, -6), (12, -2)):
            _line(surf, (240, 210, 130), (32 + dx * 0.6, 58), (32 + dx, 58 + dy), 2)
    if pose.get("stars"):
        for dx, dy in ((-7, 0), (0, -3), (7, 0)):
            _circle(surf, (255, 236, 130), 32 + dx, 10 + dy, 2)
    if pose.get("released") is not None:
        off = pose["released"]
        hx2 = cx + 26 + off
        hy2 = shoulder_y + 3
        _line(surf, pal["hilt"], (hx2 - 8, hy2), (hx2, hy2), 1)
        _circle(surf, (240, 244, 250), hx2, hy2, 1.5)
        _rect(surf, pal["sash"], hx2 - 9, hy2 - 1, 2, 3)
    if pose.get("dash_lines"):
        for i in range(2):
            _line(surf, (230, 230, 235), (48, 32 + i * 7), (58, 32 + i * 7), 1)


def _render_pose(pal: dict, style: dict, **pose) -> pygame.Surface:
    s = _surf(64, 64)
    _draw_character(s, pal, style, pose)
    return s


# ---------------------------------------------------------------------------
# Clip builders
# ---------------------------------------------------------------------------


def _player_clips() -> dict[str, tuple[list[pygame.Surface], float, bool]]:
    pal, st = PLAYER_PAL, STYLES["player"]
    f = lambda **p: _render_pose(pal, st, **p)
    clips: dict[str, tuple[list[pygame.Surface], float, bool]] = {}

    clips["idle"] = ([
        f(bob=b, front_arm=78 + a, weapon_angle=56 + a, back_arm=100, cape=w)
        for b, a, w in ((0, 0, 0), (1, 1, 0.5), (1, 1, 0), (0, -1, -0.5))
    ], 6.0, True)

    run_frames = []
    for i in range(8):
        ph = i / 8 * 2 * math.pi
        run_frames.append(f(
            stride=math.sin(ph), bob=1 if abs(math.sin(ph)) > 0.6 else 0,
            front_arm=68 + 22 * math.sin(ph), back_arm=100 - 22 * math.sin(ph),
            weapon_angle=32 + 16 * math.sin(ph), cape=-1.0 + 0.4 * math.sin(ph * 2),
            lean=1,
        ))
    clips["run"] = (run_frames, 14.0, True)

    clips["jump"] = ([
        f(stride=0.2, front_foot=(3, -4), back_foot=(-3, -1), front_arm=-25,
          back_arm=135, weapon_angle=15, cape=1.2, bob=-1),
        f(stride=0.2, front_foot=(5, -6), back_foot=(-2, -2), front_arm=-15,
          back_arm=125, weapon_angle=5, cape=0.8, bob=-1),
    ], 8.0, True)

    clips["fall"] = ([
        f(front_foot=(4, 0), back_foot=(-4, -2), front_arm=-35, back_arm=150,
          weapon_angle=-25, cape=-1.2, lean=-1),
        f(front_foot=(5, -1), back_foot=(-5, 0), front_arm=-45, back_arm=145,
          weapon_angle=-35, cape=-1.6, lean=-1),
    ], 8.0, True)

    clips["crouch"] = ([
        f(crouch=8, front_arm=55, weapon_angle=72, back_arm=100, bob=b, head_dy=1)
        for b in (0, 1)
    ], 4.0, True)

    clips["roll"] = ([f(roll=i / 6) for i in range(6)], 22.0, True)

    clips["climb"] = ([
        f(stride=0.55 if i % 2 == 0 else -0.55,
          front_arm=-95 if i % 2 == 0 else -60,
          back_arm=-60 if i % 2 == 0 else -95,
          sheathed=True, head_dy=0)
        for i in range(4)
    ], 10.0, True)

    clips["parry"] = ([
        f(front_arm=-25, weapon_angle=-82 + off, back_arm=112, lean=1, bob=b,
          glint=(47, 16, (255, 250, 210)) if i >= 2 else None)
        for i, (off, b) in enumerate(((0, 0), (-4, 0), (2, 1), (-2, 0)))
    ], 12.0, True)

    clips["attack_1"] = ([
        f(front_arm=-110, weapon_angle=-130, back_arm=80, lean=-1, stride=-0.3),
        f(front_arm=-30, weapon_angle=-70, lean=1, slash=(35, 36, 20, -140, -30, (255, 236, 160), 150)),
        f(front_arm=15, weapon_angle=5, lean=2, slash=(35, 36, 23, -130, 40, (255, 244, 190), 225)),
        f(front_arm=55, weapon_angle=55, lean=2, slash=(35, 36, 21, -60, 85, (255, 236, 160), 130)),
        f(front_arm=75, weapon_angle=60, lean=1),
    ], 15.0, False)

    clips["attack_2"] = ([
        f(front_arm=75, weapon_angle=85, lean=0, stride=-0.2),
        f(front_arm=45, weapon_angle=45, lean=1, slash=(35, 38, 20, 100, 30, (255, 236, 160), 150)),
        f(front_arm=0, weapon_angle=-50, lean=2, slash=(35, 38, 23, 100, -110, (255, 244, 190), 225)),
        f(front_arm=-40, weapon_angle=-95, lean=2, slash=(35, 38, 21, 20, -120, (255, 236, 160), 130)),
        f(front_arm=-10, weapon_angle=-40, lean=1),
    ], 15.0, False)

    clips["attack_3"] = ([
        f(front_arm=-130, weapon_angle=-150, back_arm=70, lean=-2, stride=-0.4),
        f(front_arm=-50, weapon_angle=-90, lean=1, slash=(36, 35, 24, -160, -20, (255, 236, 160), 165)),
        f(front_arm=5, weapon_angle=0, lean=3, slash=(36, 35, 27, -150, 40, (255, 250, 205), 240)),
        f(front_arm=45, weapon_angle=50, lean=3, slash=(36, 35, 24, -80, 110, (255, 236, 160), 140)),
        f(front_arm=70, weapon_angle=65, lean=1),
    ], 15.0, False)

    clips["heavy"] = ([
        f(front_arm=-100, weapon_angle=-120, crouch=1, lean=-1),
        f(front_arm=-120, weapon_angle=-100, crouch=2, lean=-1,
          glint=(46, 12, (255, 244, 170))),
        f(front_arm=-125, weapon_angle=-95, crouch=3, lean=-1,
          glint=(47, 12, (255, 255, 225))),
        f(front_arm=-80, weapon_angle=-70, crouch=1, lean=1,
          slash=(35, 34, 24, -150, -30, (255, 236, 160), 170)),
        f(front_arm=-10, weapon_angle=-10, lean=3,
          slash=(36, 36, 28, -160, 50, (255, 250, 205), 240)),
        f(front_arm=45, weapon_angle=45, lean=3,
          slash=(36, 36, 25, -60, 100, (255, 236, 160), 150)),
        f(front_arm=72, weapon_angle=62, lean=1),
    ], 9.0, False)

    clips["riposte"] = ([
        f(front_arm=-40, weapon_angle=-30, lean=-1, crouch=1, stride=-0.2),
        f(front_arm=-5, weapon_angle=-5, lean=3, slash=(42, 34, 16, -50, 50, (255, 250, 210), 180)),
        f(front_arm=0, weapon_angle=0, lean=4, stride=0.4,
          slash=(44, 34, 25, -40, 40, (255, 255, 235), 240)),
        f(front_arm=0, weapon_angle=0, lean=4, stride=0.4,
          glint=(56, 33, (255, 255, 240))),
        f(front_arm=30, weapon_angle=20, lean=2),
        f(front_arm=65, weapon_angle=50, lean=0),
    ], 15.0, False)

    clips["hurt"] = ([
        f(lean=-3, head_dx=-1, front_arm=-45, back_arm=140, weapon_angle=-95,
          stride=-0.2, cape=1.2),
        f(lean=-4, head_dx=-1, front_arm=-55, back_arm=145, weapon_angle=-105,
          stride=-0.3, cape=1.5),
        f(lean=-2, head_dx=0, front_arm=-35, back_arm=130, weapon_angle=-85,
          stride=-0.1, cape=0.8),
    ], 14.0, False)

    clips["dead"] = ([f(dead_t=i / 5) for i in range(6)], 9.0, False)

    clips["stunned"] = ([
        f(crouch=6, lean=l, front_arm=88, weapon_angle=96, back_arm=100,
          head_dy=2, stars=True)
        for l in (0, 1, 0)
    ], 6.0, True)

    return clips


def _swordsman_clips() -> dict[str, tuple[list[pygame.Surface], float, bool]]:
    pal, st = SWORDSMAN_PAL, STYLES["swordsman"]
    f = lambda **p: _render_pose(pal, st, **p)
    clips: dict[str, tuple[list[pygame.Surface], float, bool]] = {}
    clips["idle"] = ([
        f(bob=b, front_arm=80 + a, weapon_angle=55 + a, back_arm=100)
        for b, a in ((0, 0), (1, 1), (1, 1), (0, -1))
    ], 6.0, True)
    clips["walk"] = ([
        f(stride=math.sin(i / 6 * 2 * math.pi),
          bob=1 if abs(math.sin(i / 6 * 2 * math.pi)) > 0.6 else 0,
          front_arm=72 + 15 * math.sin(i / 6 * 2 * math.pi),
          weapon_angle=42 + 14 * math.sin(i / 6 * 2 * math.pi),
          back_arm=100 - 15 * math.sin(i / 6 * 2 * math.pi))
        for i in range(6)
    ], 9.0, True)
    clips["alert"] = ([
        f(lean=1, front_arm=-10 + a, weapon_angle=-45 + a, back_arm=105,
          mark=(52, 4) if i >= 1 else None)
        for i, a in enumerate((0, 2, 0, -2))
    ], 7.0, True)
    clips["windup"] = ([
        f(front_arm=-60, weapon_angle=-110, back_arm=95, lean=-1),
        f(front_arm=-100, weapon_angle=-130, back_arm=90, lean=-2),
        f(front_arm=-115, weapon_angle=-120, back_arm=85, crouch=1, lean=-2,
          glint=(49, 10, (255, 240, 160))),
        f(front_arm=-110, weapon_angle=-100, back_arm=85, crouch=1, lean=-1,
          glint=(50, 12, (255, 250, 210))),
    ], 15.0, False)
    clips["active"] = ([
        f(front_arm=-30, weapon_angle=-50, lean=2,
          slash=(36, 36, 21, -140, -20, (255, 228, 150), 175)),
        f(front_arm=20, weapon_angle=10, lean=3,
          slash=(36, 36, 24, -150, 50, (255, 240, 180), 235)),
        f(front_arm=60, weapon_angle=60, lean=2,
          slash=(36, 36, 21, -50, 100, (255, 228, 150), 135)),
    ], 20.0, False)
    clips["rec"] = ([
        f(front_arm=75, weapon_angle=68, lean=2, bob=1),
        f(front_arm=80, weapon_angle=62, lean=1, bob=1),
        f(front_arm=82, weapon_angle=58, lean=1, bob=0),
        f(front_arm=80, weapon_angle=55, lean=0, bob=0),
    ], 9.0, False)
    clips["stunned"] = ([
        f(crouch=6, lean=l, front_arm=88, weapon_angle=98, back_arm=100,
          head_dy=2, stars=True)
        for l in (0, 1, 0)
    ], 6.0, True)
    clips["hurt"] = ([
        f(lean=-3, front_arm=-40, weapon_angle=-90, back_arm=135, stride=-0.2),
        f(lean=-4, front_arm=-50, weapon_angle=-100, back_arm=140, stride=-0.3),
    ], 12.0, False)
    clips["dead"] = ([f(dead_t=i / 4) for i in range(5)], 8.0, False)
    return clips


def _archer_clips() -> dict[str, tuple[list[pygame.Surface], float, bool]]:
    pal, st = ARCHER_PAL, STYLES["archer"]
    f = lambda **p: _render_pose(pal, st, **p)
    clips: dict[str, tuple[list[pygame.Surface], float, bool]] = {}
    clips["idle"] = ([
        f(bob=b, front_arm=56 + a, back_arm=100)
        for b, a in ((0, 0), (1, 1), (1, 1), (0, -1))
    ], 6.0, True)
    clips["walk"] = ([
        f(stride=math.sin(i / 6 * 2 * math.pi),
          bob=1 if abs(math.sin(i / 6 * 2 * math.pi)) > 0.6 else 0,
          front_arm=52 + 12 * math.sin(i / 6 * 2 * math.pi),
          back_arm=100 - 15 * math.sin(i / 6 * 2 * math.pi))
        for i in range(6)
    ], 9.0, True)
    clips["alert"] = ([
        f(lean=1, front_arm=14 + a, back_arm=110, bow_draw=0.25,
          mark=(52, 4) if i >= 1 else None)
        for i, a in enumerate((0, 2, 0, -2))
    ], 7.0, True)
    clips["windup"] = ([
        f(lean=-1, front_arm=0, back_arm=160, bow_draw=0.3),
        f(lean=-1, front_arm=0, back_arm=170, bow_draw=0.55),
        f(lean=-1, front_arm=0, back_arm=175, bow_draw=0.8,
          glint=(48, 33, (220, 255, 200))),
        f(lean=-1, front_arm=0, back_arm=175, bow_draw=1.0,
          glint=(50, 33, (240, 255, 220))),
    ], 12.0, False)
    clips["active"] = ([
        f(lean=1, front_arm=0, back_arm=120, bow_draw=0.0, released=0),
        f(lean=1, front_arm=0, back_arm=115, bow_draw=0.0, released=6),
        f(lean=1, front_arm=2, back_arm=110, bow_draw=0.0, released=12),
    ], 20.0, False)
    clips["rec"] = ([
        f(front_arm=16, back_arm=110, lean=1),
        f(front_arm=30, back_arm=108, lean=0),
        f(front_arm=42, back_arm=104, lean=0),
        f(front_arm=52, back_arm=100, lean=0),
    ], 9.0, False)
    clips["stunned"] = ([
        f(crouch=6, lean=l, front_arm=78, back_arm=100, head_dy=2, stars=True)
        for l in (0, 1, 0)
    ], 6.0, True)
    clips["hurt"] = ([
        f(lean=-3, front_arm=30, back_arm=130, stride=-0.2),
        f(lean=-4, front_arm=20, back_arm=140, stride=-0.3),
    ], 12.0, False)
    clips["dead"] = ([f(dead_t=i / 4) for i in range(5)], 8.0, False)
    return clips


def _shield_bearer_clips() -> dict[str, tuple[list[pygame.Surface], float, bool]]:
    pal, st = SHIELD_PAL, STYLES["shield_bearer"]
    f = lambda **p: _render_pose(pal, st, **p)
    clips: dict[str, tuple[list[pygame.Surface], float, bool]] = {}
    clips["idle"] = ([
        f(bob=b, front_arm=80, back_arm=100, shield_y=sy)
        for b, sy in ((0, 0), (1, 1), (1, 1), (0, 0))
    ], 5.0, True)
    clips["walk"] = ([
        f(stride=math.sin(i / 6 * 2 * math.pi) * 0.8,
          bob=1 if abs(math.sin(i / 6 * 2 * math.pi)) > 0.6 else 0,
          front_arm=80, back_arm=100, shield_x=1)
        for i in range(6)
    ], 8.0, True)
    clips["alert"] = ([
        f(lean=1, front_arm=70, back_arm=105, shield_x=1, shield_y=-1,
          mark=(54, 4) if i >= 1 else None)
        for i in range(4)
    ], 7.0, True)
    clips["windup"] = ([
        f(crouch=1, lean=-1, front_arm=65, back_arm=110, shield_x=-1, shield_y=-1),
        f(crouch=1, lean=-2, front_arm=60, back_arm=112, shield_x=-2, shield_y=-2),
        f(crouch=2, lean=-2, front_arm=58, back_arm=112, shield_x=-2, shield_y=-2,
          glint=(23, 28, (255, 236, 170))),
        f(crouch=2, lean=-1, front_arm=60, back_arm=112, shield_x=-1, shield_y=-2,
          glint=(23, 28, (255, 250, 215))),
    ], 14.0, False)
    clips["active"] = ([
        f(lean=2, front_arm=40, back_arm=120, shield_x=5, shield_y=-1,
          dash_lines=True, slash=(36, 38, 22, -45, 45, (240, 232, 205), 170)),
        f(lean=3, front_arm=35, back_arm=125, shield_x=8, shield_y=-1,
          dash_lines=True, slash=(38, 38, 25, -55, 55, (255, 245, 220), 230)),
        f(lean=2, front_arm=55, back_arm=115, shield_x=4, shield_y=0,
          dash_lines=True, slash=(36, 38, 21, -40, 40, (240, 232, 205), 130)),
    ], 20.0, False)
    clips["rec"] = ([
        f(lean=1, front_arm=70, back_arm=105, shield_x=2),
        f(lean=1, front_arm=75, back_arm=102, shield_x=1),
        f(lean=0, front_arm=78, back_arm=100, shield_x=0),
        f(lean=0, front_arm=80, back_arm=100, shield_x=0),
    ], 8.0, False)
    clips["stunned"] = ([
        f(crouch=6, lean=l, front_arm=88, back_arm=100, shield_y=7, head_dy=2,
          stars=True)
        for l in (0, 1, 0)
    ], 6.0, True)
    clips["hurt"] = ([
        f(lean=-3, front_arm=75, back_arm=130, shield_x=-1, stride=-0.2),
        f(lean=-4, front_arm=70, back_arm=135, shield_x=-2, stride=-0.3),
    ], 12.0, False)
    clips["dead"] = ([f(dead_t=i / 4) for i in range(5)], 8.0, False)
    return clips


def _warden_clips() -> dict[str, tuple[list[pygame.Surface], float, bool]]:
    pal, st = WARDEN_PAL, STYLES["iron_warden"]
    f = lambda **p: _render_pose(pal, st, **p)
    clips: dict[str, tuple[list[pygame.Surface], float, bool]] = {}
    clips["idle"] = ([
        f(bob=b, front_arm=78 + a, weapon_angle=52 + a, back_arm=100, cape=w)
        for b, a, w in ((0, 0, 0), (1, 1, 0.5), (1, 1, 0), (0, -1, -0.5))
    ], 5.0, True)
    clips["walk"] = ([
        f(stride=math.sin(i / 6 * 2 * math.pi) * 0.9,
          bob=1 if abs(math.sin(i / 6 * 2 * math.pi)) > 0.6 else 0,
          front_arm=74, weapon_angle=46 + 10 * math.sin(i / 6 * 2 * math.pi),
          back_arm=100 - 12 * math.sin(i / 6 * 2 * math.pi), cape=-0.5)
        for i in range(6)
    ], 7.0, True)
    clips["alert"] = ([
        f(lean=1, front_arm=-20, weapon_angle=-55, back_arm=105,
          mark=(54, 2) if i >= 1 else None)
        for i in range(4)
    ], 6.0, True)
    clips["windup"] = ([
        f(front_arm=-70, weapon_angle=-100, lean=-2, crouch=1),
        f(front_arm=-100, weapon_angle=-120, lean=-2, crouch=1),
        f(front_arm=-110, weapon_angle=-110, lean=-2, crouch=2,
          glint=(50, 8, (255, 236, 160))),
        f(front_arm=-105, weapon_angle=-95, lean=-1, crouch=2,
          glint=(52, 10, (255, 250, 215))),
    ], 9.0, False)
    clips["active"] = ([
        f(front_arm=-20, weapon_angle=-40, lean=2,
          slash=(36, 38, 24, -140, -20, (255, 230, 150), 180)),
        f(front_arm=20, weapon_angle=20, lean=3,
          slash=(36, 38, 28, -150, 50, (255, 244, 190), 240)),
        f(front_arm=60, weapon_angle=70, lean=2, slash=(36, 38, 24, -50, 100, (255, 230, 150), 140)),
    ], 15.0, False)
    clips["sweep_windup"] = ([
        f(front_arm=-60, weapon_angle=-90, lean=-1, crouch=1),
        f(front_arm=-85, weapon_angle=-110, lean=-2, crouch=1),
        f(front_arm=-95, weapon_angle=-105, lean=-2, crouch=2,
          glint=(48, 10, (255, 236, 160))),
        f(front_arm=-90, weapon_angle=-95, lean=-1, crouch=2,
          glint=(50, 12, (255, 250, 215))),
    ], 10.0, False)
    clips["sweep_active"] = ([
        f(front_arm=-10, weapon_angle=-30, lean=2,
          slash=(36, 38, 22, -130, -20, (255, 230, 150), 175)),
        f(front_arm=30, weapon_angle=20, lean=3,
          slash=(36, 38, 26, -145, 45, (255, 244, 190), 235)),
        f(front_arm=65, weapon_angle=70, lean=2,
          slash=(36, 38, 23, -45, 95, (255, 230, 150), 135)),
    ], 20.0, False)
    clips["slam_windup"] = ([
        f(front_arm=-85, weapon_angle=-85, lean=-1, crouch=1),
        f(front_arm=-100, weapon_angle=-92, lean=-2, crouch=2),
        f(front_arm=-108, weapon_angle=-96, lean=-2, crouch=3,
          glint=(32, 6, (255, 236, 160))),
        f(front_arm=-110, weapon_angle=-98, lean=-1, crouch=3,
          glint=(32, 6, (255, 250, 220))),
    ], 8.0, False)
    clips["slam_active"] = ([
        f(front_arm=60, weapon_angle=80, lean=2, impact=True),
        f(front_arm=82, weapon_angle=92, lean=3, impact=True),
        f(front_arm=76, weapon_angle=88, lean=2, impact=True),
    ], 18.0, False)
    clips["rec"] = ([
        f(front_arm=78, weapon_angle=66, lean=2, bob=1),
        f(front_arm=80, weapon_angle=60, lean=1, bob=1),
        f(front_arm=80, weapon_angle=56, lean=1, bob=0),
        f(front_arm=78, weapon_angle=52, lean=0, bob=0),
    ], 7.0, False)
    clips["stunned"] = ([
        f(crouch=7, lean=l, front_arm=88, weapon_angle=95, back_arm=100,
          head_dy=2, stars=True)
        for l in (0, 1, 0)
    ], 5.0, True)
    clips["hurt"] = ([
        f(lean=-3, front_arm=-35, weapon_angle=-80, back_arm=130, stride=-0.2),
        f(lean=-4, front_arm=-45, weapon_angle=-95, back_arm=135, stride=-0.3),
    ], 10.0, False)
    clips["dead"] = ([f(dead_t=i / 4) for i in range(5)], 7.0, False)
    return clips


def _npc_clips(kind: str) -> dict[str, tuple[list[pygame.Surface], float, bool]]:
    if kind == "merchant":
        pal, st = MERCHANT_PAL, STYLES["merchant"]
    else:
        pal, st = CHRONICLER_PAL, STYLES["chronicler"]
    f = lambda **p: _render_pose(pal, st, **p)
    idle = [
        f(bob=b, front_arm=70 + a, back_arm=100 + a, weapon_angle=2)
        for b, a in ((0, 0), (1, 1), (1, 1), (0, -1))
    ]
    return {"idle": (idle, 5.0, True)}


# ---------------------------------------------------------------------------
# Public sheet API (PNG override + procedural fallback)
# ---------------------------------------------------------------------------


def _load_png_clip(kind: str, clip: str) -> list[pygame.Surface] | None:
    folder = _ASSET_DIR / kind
    if not folder.is_dir():
        return None
    files = sorted(folder.glob(f"{clip}_*.png"))
    if not files:
        return None
    frames = []
    for path in files:
        image = pygame.image.load(str(path))
        try:
            image = image.convert_alpha()
        except pygame.error:
            pass
        frames.append(image)
    return frames


def get_animations(kind: str) -> dict[str, Animation]:
    """Return cached Animation objects for a character/entity kind."""
    if kind in _sheet_cache:
        return _sheet_cache[kind]
    if kind == "player":
        raw = _player_clips()
    elif kind == "swordsman":
        raw = _swordsman_clips()
    elif kind == "archer":
        raw = _archer_clips()
    elif kind == "shield_bearer":
        raw = _shield_bearer_clips()
    elif kind == "iron_warden":
        raw = _warden_clips()
    elif kind in ("merchant", "chronicler"):
        raw = _npc_clips(kind)
    else:
        raw = _player_clips()

    animations: dict[str, Animation] = {}
    for clip, (frames, fps, loop) in raw.items():
        override = _load_png_clip(kind, clip)
        if override:
            frames = override
        animations[clip] = Animation(clip, frames, fps=fps, loop=loop)
    _sheet_cache[kind] = animations
    return animations


def get_prop_animations(kind: str) -> dict[str, Animation]:
    """Animated pickups/props: seal (8f), altar (4f)."""
    if kind in _prop_cache:
        return _prop_cache[kind]
    if kind == "seal":
        frames = []
        for i in range(8):
            s = _surf(24, 24)
            phase = i / 8 * 2 * math.pi
            bob = int(round(math.sin(phase) * 1.5))
            half_w = max(3, int(round(abs(math.cos(phase)) * 7) + 1))
            cy = 12 + bob
            # glow halo
            glow = _surf(24, 24)
            pygame.draw.ellipse(glow, (255, 215, 90, 70), (12 - 10, cy - 8, 20, 16))
            s.blit(glow, (0, 0))
            pygame.draw.polygon(s, (255, 196, 52),
                                [(12, cy - 8), (12 + half_w, cy), (12, cy + 8), (12 - half_w, cy)])
            pygame.draw.polygon(s, (255, 238, 150),
                                [(12, cy - 5), (12 + max(1, half_w // 2), cy),
                                 (12, cy + 5), (12 - max(1, half_w // 2), cy)])
            frames.append(s)
        anim = {"idle": Animation("idle", frames, fps=8.0, loop=True)}
    elif kind == "altar":
        frames = []
        for i in range(4):
            s = _surf(32, 48)
            # Stone base
            _rect(s, (72, 66, 86), 5, 34, 22, 10)
            _rect(s, (96, 88, 110), 3, 40, 26, 6)
            _rect(s, (56, 50, 68), 8, 30, 16, 6)
            # Hourglass frame
            _rect(s, (196, 158, 72), 10, 12, 12, 3)
            _rect(s, (196, 158, 72), 10, 31, 12, 3)
            _rect(s, (224, 188, 96), 11, 15, 2, 16)
            _rect(s, (224, 188, 96), 19, 15, 2, 16)
            _rect(s, (186, 228, 236), 13, 16, 6, 6)
            _rect(s, (255, 214, 92), 14, 24, 4, 6)
            # Animated cyan/gold flame above
            flick = (i % 2) * 2
            pygame.draw.polygon(s, (90, 232, 214), [(16, 4 - flick), (21, 10), (16, 12), (11, 10)])
            pygame.draw.polygon(s, (235, 255, 245), [(16, 7 - flick // 2), (18, 11), (16, 12), (14, 11)])
            # Sparkle
            if i in (1, 3):
                _circle(s, (255, 238, 170), 6 + i * 5, 8 + (i % 2) * 5, 1)
            frames.append(s)
        anim = {"idle": Animation("idle", frames, fps=6.0, loop=True)}
    else:
        anim = {"idle": Animation("idle", [_surf(16, 16)], fps=1.0, loop=True)}
    _prop_cache[kind] = anim
    return anim


def get_arrow_surface(reflected: bool = False) -> pygame.Surface:
    """Static 16x8 arrow sprite (normal steel or parry-reflected gold)."""
    key = "arrow_reflected" if reflected else "arrow"
    if key not in _prop_cache:
        s = _surf(16, 8)
        shaft = (255, 215, 80) if reflected else (214, 196, 160)
        head = (255, 244, 170) if reflected else (232, 238, 246)
        fletch = (255, 170, 70) if reflected else (196, 62, 62)
        _line(s, shaft, (3, 4), (12, 4), 1)
        pygame.draw.polygon(s, head, [(15, 4), (10, 1), (10, 7)])
        _rect(s, fletch, 1, 2, 3, 2)
        _rect(s, fletch, 1, 5, 3, 2)
        if reflected:
            _circle(s, (255, 250, 210), 12, 4, 1)
        _prop_cache[key] = {"idle": Animation("idle", [s], fps=1.0, loop=True)}
    return _prop_cache[key]["idle"].frames[0]


def get_tile_sprite(tile: int) -> pygame.Surface | None:
    """32x32 environment tile sprite (cached)."""
    if tile in _tile_cache:
        return _tile_cache[tile]
    if tile == 0:
        return None
    s = _surf(32, 32)
    if tile == 1:  # Solid dungeon brick
        s.fill((56, 46, 68))
        _rect(s, (72, 60, 88), 0, 0, 32, 2)
        _rect(s, (40, 33, 52), 0, 14, 32, 2)
        _rect(s, (40, 33, 52), 15, 2, 2, 12)
        _rect(s, (40, 33, 52), 7, 16, 2, 14)
        _rect(s, (40, 33, 52), 23, 16, 2, 14)
        _rect(s, (78, 66, 94), 3, 4, 9, 2)
        _rect(s, (78, 66, 94), 19, 4, 9, 2)
        _rect(s, (78, 66, 94), 11, 19, 9, 2)
    elif tile == 2:  # One-way wooden platform
        _rect(s, (108, 80, 56), 0, 0, 32, 7)
        _rect(s, (140, 106, 74), 0, 0, 32, 2)
        _rect(s, (72, 52, 36), 0, 7, 32, 2)
        _rect(s, (84, 60, 42), 6, 3, 8, 2)
        _rect(s, (84, 60, 42), 20, 3, 8, 2)
    elif tile == 3:  # Ladder
        _rect(s, (142, 106, 66), 5, 0, 4, 32)
        _rect(s, (142, 106, 66), 23, 0, 4, 32)
        for y in (4, 13, 22, 28):
            _rect(s, (176, 136, 86), 5, y, 22, 3)
    elif tile == 4:  # Spikes
        _rect(s, (52, 44, 60), 0, 25, 32, 7)
        for x in (0, 10, 20):
            pygame.draw.polygon(s, (198, 204, 216),
                                [(x + 1, 25), (x + 6, 6), (x + 11, 25)])
            pygame.draw.polygon(s, (240, 244, 252),
                                [(x + 5, 25), (x + 6, 6), (x + 8, 25)])
            _rect(s, (196, 62, 62), x + 5, 6, 2, 4)
    elif tile == 5:  # Crumbling floor
        _rect(s, (104, 78, 56), 0, 0, 32, 8)
        _rect(s, (134, 102, 72), 0, 0, 32, 2)
        _rect(s, (68, 48, 34), 0, 8, 32, 2)
        _line(s, (58, 40, 28), (8, 2), (12, 8), 1)
        _line(s, (58, 40, 28), (20, 0), (17, 7), 1)
        _line(s, (58, 40, 28), (26, 3), (28, 8), 1)
    elif tile == 7:  # Cracked breakable wall
        s.fill((72, 62, 84))
        _rect(s, (92, 80, 104), 0, 0, 32, 2)
        _rect(s, (48, 40, 58), 0, 15, 32, 2)
        _line(s, (222, 202, 130), (10, 0), (16, 12), 1)
        _line(s, (222, 202, 130), (16, 12), (11, 22), 1)
        _line(s, (222, 202, 130), (16, 12), (24, 20), 1)
        _line(s, (222, 202, 130), (24, 20), (21, 31), 1)
    else:
        s.fill((80, 80, 80))
    _tile_cache[tile] = s
    return s


def get_vial_sprite() -> pygame.Surface:
    s = _surf(16, 16)
    _rect(s, (210, 220, 230), 6, 2, 4, 2)
    _rect(s, (180, 190, 200), 5, 4, 6, 2)
    _rect(s, (220, 64, 70), 4, 6, 8, 8)
    _rect(s, (255, 130, 130), 6, 7, 2, 4)
    _rect(s, (240, 240, 245), 5, 5, 2, 2)
    return s


def clear_caches() -> None:
    """Testing helper to drop cached surfaces/animations."""
    from systems.animator import Animator

    _sheet_cache.clear()
    _tile_cache.clear()
    _prop_cache.clear()
    Animator._flash_cache.clear()
