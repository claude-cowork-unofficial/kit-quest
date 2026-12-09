"""Woof, the hero dog, drawn natively at 2x detail (32 px wide frames), facing right."""
import math
import numpy as np
import pygame
from hd_art import OUT, mix, lighten, darken, to_arr, to_surf, shift

PAL = dict(fur=(214, 150, 74), furd=(170, 104, 50), furl=(240, 194, 122), cream=(250, 238, 214), creamd=(214, 192, 160),
           ear=(118, 70, 40), eard=(84, 46, 28), nose=(36, 22, 28), collar=(222, 46, 62), collard=(150, 26, 46),
           tag=(255, 214, 80), eye=(28, 18, 30))
FIRE = dict(PAL, fur=(250, 246, 236), furd=(214, 200, 190), furl=(255, 255, 255), cream=(255, 220, 130), creamd=(230, 180, 90),
            ear=(232, 84, 60), eard=(170, 46, 40), collar=(70, 120, 240), collard=(40, 70, 170))


def ell(s, c, r):
    pygame.draw.ellipse(s, c, pygame.Rect(r))


def limb(s, c, a, b, w):
    pygame.draw.line(s, c, a, b, w)
    pygame.draw.circle(s, c, a, w // 2)
    pygame.draw.circle(s, c, b, w // 2)


def finish(s):
    """1 px outline around the silhouette plus soft top-left lighting."""
    a = to_arr(s)
    op = a[..., 3] > 0
    ring = np.zeros_like(op)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        ring |= shift(op, dy, dx, False)
    ring &= ~op
    rgb = a[..., :3].astype(float)
    lit = op & ~shift(op, 1, 0, False)
    dark = op & ~shift(op, -1, 0, False)
    rgb = np.where(lit[..., None], rgb + (255 - rgb) * 0.25, rgb)
    rgb = np.where(dark[..., None], rgb * 0.8, rgb)
    a[..., :3] = rgb.astype(np.int32)
    a[ring] = (*OUT, 255)
    return to_surf(a)


# leg swing per frame: (back leg angle, front leg angle) in degrees from straight down; + is forward
POSES = {"stand": (0, 0), "walk1": (-28, 24), "walk2": (0, 0), "walk3": (24, -28), "jump": (-40, 35)}


def dog(form, frame, fire=False, dead=False):
    P = FIRE if fire else PAL
    big = form == "big"
    w, h = 32, (48 if big else 32)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    bob = 1 if frame in ("walk1", "walk3") else 0
    # geometry
    if big:
        hx, hy, hr = 17, 10, 8              # head centre / radius
        body = (9, 18 - bob, 15, 22)
        hip_y, leg_len, leg_w = 37 - bob, 9, 5
        sh_y = 22 - bob
    else:
        hx, hy, hr = 17, 9 + bob, 7
        body = (10, 15, 12, 12)
        hip_y, leg_len, leg_w = 25, 5, 4
        sh_y = 18
        if frame == "jump":
            hy -= 1
    ba, fa = POSES[frame]
    # tail (behind everything), wagging with the walk cycle
    wag = {"stand": 0, "walk1": -3, "walk2": 0, "walk3": 3, "jump": -5}[frame]
    tb = (body[0] + 2, body[1] + body[3] - 6)
    tm = (tb[0] - 5, tb[1] - 5 + wag // 2)
    tt = (tb[0] - 6 + wag // 2, tb[1] - 11 + wag)
    limb(s, P["furd"], tb, tm, 4)
    limb(s, P["fur"], tm, tt, 4)
    pygame.draw.circle(s, P["cream"], tt, 2)
    # back leg + back arm (darker, behind body)
    def leg(x, ang, col, pawc):
        r = math.radians(ang)
        ex, ey = x + math.sin(r) * leg_len, hip_y + math.cos(r) * leg_len
        limb(s, col, (x, hip_y), (int(ex), int(ey)), leg_w)
        ell(s, pawc, (int(ex) - leg_w // 2, int(ey) - 1, leg_w + 3, 4 if not big else 5))
    leg(body[0] + 4, ba, P["furd"], P["creamd"])
    arm_len = 6 if not big else 8
    r = math.radians(-ba * 1.2 + 10)
    limb(s, P["furd"], (body[0] + 6, sh_y + 2), (int(body[0] + 6 + math.sin(r) * arm_len), int(sh_y + 2 + math.cos(r) * arm_len)), 3 if not big else 4)
    # body
    ell(s, P["fur"], body)
    ell(s, P["cream"], (body[0] + body[2] // 2 - 1, body[1] + 3, body[2] // 2 + 1, body[3] - 5))
    # front leg + front arm
    leg(body[0] + body[2] - 4, fa, P["fur"], P["cream"])
    r = math.radians(-fa * 1.2 + 30)
    end = (int(body[0] + body[2] - 2 + math.sin(r) * arm_len), int(sh_y + 2 + math.cos(r) * arm_len))
    limb(s, P["fur"], (body[0] + body[2] - 3, sh_y + 2), end, 3 if not big else 4)
    pygame.draw.circle(s, P["cream"], end, 2)
    # collar
    cy = body[1] + 1
    pygame.draw.rect(s, P["collar"], (body[0] + 1, cy, body[2] - 1, 3), border_radius=1)
    pygame.draw.line(s, P["collard"], (body[0] + 1, cy + 2), (body[0] + body[2] - 1, cy + 2))
    pygame.draw.circle(s, P["tag"], (body[0] + body[2] - 3, cy + 4), 2)
    # head
    pygame.draw.circle(s, P["fur"], (hx, hy), hr)
    pygame.draw.circle(s, P["furl"], (hx - 2, hy - 3), hr // 2)
    pygame.draw.circle(s, P["fur"], (hx - 1, hy - 1), hr // 2)
    # snout
    sw = 9 if not big else 10
    ell(s, P["cream"], (hx + 1, hy, sw, 6))
    ell(s, P["creamd"], (hx + 2, hy + 4, sw - 2, 2))
    pygame.draw.circle(s, P["nose"], (hx + sw, hy + 1), 2)
    s.set_at((hx + sw - 1, hy), lighten(P["nose"], 0.6))
    pygame.draw.line(s, P["creamd"], (hx + 4, hy + 5), (hx + sw - 1, hy + 4))
    # eye
    ex, ey = hx + 2, hy - 3
    if dead:
        pygame.draw.line(s, P["eye"], (ex - 2, ey - 2), (ex + 2, ey + 2), 1)
        pygame.draw.line(s, P["eye"], (ex - 2, ey + 2), (ex + 2, ey - 2), 1)
        pygame.draw.rect(s, (230, 90, 110), (hx + 5, hy + 5, 3, 3), border_radius=1)
    else:
        ell(s, P["eye"], (ex - 1, ey - 2, 3, 4))
        s.set_at((ex, ey - 1), (255, 255, 255))
        pygame.draw.line(s, P["furd"], (ex - 2, ey - 4), (ex + 2, ey - 4))
    # floppy ear
    flap = {"stand": 0, "walk1": 1, "walk2": 0, "walk3": -1, "jump": -3}[frame]
    ear = [(hx - 4, hy - hr + 1), (hx - 1, hy - hr + 2), (hx - 3, hy + 5 + flap), (hx - 7, hy + 6 + flap), (hx - 9, hy + 1)]
    pygame.draw.polygon(s, P["ear"], ear)
    pygame.draw.line(s, P["eard"], (hx - 6, hy - 1), (hx - 5, hy + 4 + flap), 2)
    return finish(s)


def all_frames():
    out = {}
    for form in ("small", "big"):
        for fr in POSES:
            for fire in (0, 1):
                out[f"kit_{form}_{fr}_{fire}"] = dog(form, fr, bool(fire))
    out["kit_dead"] = dog("small", "jump", False, dead=True)
    return out
