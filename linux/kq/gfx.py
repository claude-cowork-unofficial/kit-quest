"""16-bit style tiles and parallax backgrounds, generated in code."""
import math
import random

import pygame

from .config import W, H, TILE

OUT = (36, 22, 34)
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

# theme: top(light, mid, dark) , fill(mid, dark, light), accent
THEMES = [
    dict(top=((150, 232, 104), (88, 196, 72), (44, 136, 56)), fill=((178, 112, 66), (138, 82, 48), (206, 144, 90)),
         brick=((200, 96, 56), (150, 62, 40), (232, 140, 90)), sky=((96, 170, 250), (186, 226, 255))),
    dict(top=((255, 234, 170), (238, 204, 124), (198, 158, 88)), fill=((216, 160, 92), (178, 118, 62), (238, 192, 124)),
         brick=((214, 140, 70), (164, 96, 48), (240, 182, 110)), sky=((250, 160, 90), (255, 220, 150))),
    dict(top=((255, 255, 255), (234, 244, 255), (176, 200, 236)), fill=((124, 172, 224), (88, 128, 192), (176, 214, 246)),
         brick=((110, 150, 210), (72, 100, 170), (170, 200, 240)), sky=((150, 190, 240), (230, 240, 255))),
    dict(top=((140, 96, 100), (100, 66, 76), (64, 40, 52)), fill=((76, 50, 62), (52, 34, 46), (104, 72, 84)),
         brick=((120, 60, 60), (80, 36, 40), (160, 90, 80)), sky=((70, 20, 30), (160, 50, 30))),
]
CASTLE = dict(fill=((116, 112, 132), (78, 74, 96), (154, 150, 170)))


def _px(s, x, y, c):
    s.set_at((x, y), c)


def make_tiles(theme, castle=False):
    th = THEMES[theme]
    T = {}
    rnd = random.Random(theme * 11 + castle)
    # ---- ground fill
    fill = pygame.Surface((TILE, TILE))
    fm, fd, fl = (CASTLE if castle else th)["fill"]
    fill.fill(fm)
    if castle:
        for y in range(16):
            for x in range(16):
                if y in (0, 8) or (x == (0 if y < 8 else 8)):
                    _px(fill, x, y, fd)
                elif y in (1, 9) or x == (1 if y < 8 else 9):
                    _px(fill, x, y, fl)
    else:
        for i in range(10):
            x, y = rnd.randrange(16), rnd.randrange(16)
            pygame.draw.rect(fill, fd, (x, y, 2, 2))
            _px(fill, (x + 1) % 16, (y + 2) % 16, fl)
        for y in range(16):
            for x in range(16):
                if BAYER[y % 4][x % 4] < 2 and (x + y * 3) % 5 == 0:
                    _px(fill, x, y, fd)
    T["fill"] = fill
    # ---- ground top
    top = fill.copy()
    if castle:
        pygame.draw.rect(top, fl, (0, 0, 16, 2))
    else:
        tl, tm, td = th["top"]
        for x in range(16):
            h = 5 + (1 if (x * 7) % 5 == 0 else 0) + (1 if (x * 3) % 7 == 0 else 0)
            for y in range(h):
                c = tm
                if y == 0:
                    c = tl
                elif y == h - 1:
                    c = td
                elif y == 1 and x % 3 == 0:
                    c = tl
                _px(top, x, y, c)
        if theme == 3:
            for x in (3, 11):
                _px(top, x, 6, (255, 140, 40))
                _px(top, x + 1, 7, (255, 90, 30))
    T["top"] = top
    # ---- brick
    bm, bd, bl = th["brick"] if not castle else CASTLE["fill"]
    br = pygame.Surface((TILE, TILE))
    br.fill(bm)
    for y in (0, 4, 8, 12):
        pygame.draw.line(br, bd, (0, y + 3), (15, y + 3))
        pygame.draw.line(br, bl, (0, y), (15, y))
        off = 0 if (y // 4) % 2 == 0 else 8
        for x in (off, (off + 8) % 16):
            pygame.draw.line(br, bd, (x, y), (x, y + 3))
            if x + 1 < 16:
                pygame.draw.line(br, bl, (x + 1, y + 1), (x + 1, y + 2))
    pygame.draw.rect(br, OUT, (0, 0, 16, 16), 1)
    T["brick"] = br
    # ---- lucky block (gold with star emblem), 4 shine frames
    for f in range(4):
        lk = pygame.Surface((TILE, TILE))
        lk.fill((236, 168, 40))
        pygame.draw.rect(lk, (255, 220, 110), (1, 1, 14, 2))
        pygame.draw.rect(lk, (255, 220, 110), (1, 1, 2, 14))
        pygame.draw.rect(lk, (176, 104, 24), (1, 13, 14, 2))
        pygame.draw.rect(lk, (176, 104, 24), (13, 1, 2, 14))
        for (x, y) in ((2, 2), (13, 2), (2, 13), (13, 13)):
            _px(lk, x, y, OUT)
        star = [(8, 4), (9, 6), (12, 7), (10, 9), (11, 12), (8, 10), (5, 12), (6, 9), (4, 7), (7, 6)]
        col = [(255, 255, 255), (255, 248, 200), (255, 236, 150), (255, 248, 200)][f]
        pygame.draw.polygon(lk, (150, 80, 20), [(x + 1, y + 1) for x, y in star])
        pygame.draw.polygon(lk, col, star)
        pygame.draw.rect(lk, OUT, (0, 0, 16, 16), 1)
        T["lucky%d" % f] = lk
    used = pygame.Surface((TILE, TILE))
    used.fill((150, 100, 64))
    pygame.draw.rect(used, (190, 140, 96), (1, 1, 14, 1))
    pygame.draw.rect(used, (110, 70, 44), (1, 14, 14, 1))
    for (x, y) in ((3, 3), (12, 3), (3, 12), (12, 12)):
        _px(used, x, y, OUT)
    pygame.draw.rect(used, OUT, (0, 0, 16, 16), 1)
    T["used"] = used
    # ---- hard block (beveled stone)
    hd = pygame.Surface((TILE, TILE))
    base = (170, 160, 150) if theme != 2 else (170, 200, 230)
    if theme == 3 or castle:
        base = (130, 120, 140)
    hd.fill(base)
    lt = tuple(min(255, c + 50) for c in base)
    dk = tuple(max(0, c - 60) for c in base)
    pygame.draw.polygon(hd, lt, [(0, 0), (15, 0), (12, 3), (3, 3), (3, 12), (0, 15)])
    pygame.draw.polygon(hd, dk, [(15, 15), (0, 15), (3, 12), (12, 12), (12, 3), (15, 0)])
    pygame.draw.rect(hd, OUT, (0, 0, 16, 16), 1)
    T["hard"] = hd
    # ---- semi-solid platform (wooden / ice / stone ledge)
    sm = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    pc = [(180, 120, 70), (200, 150, 90), (160, 210, 250), (110, 80, 90)][theme]
    pygame.draw.rect(sm, OUT, (0, 0, 16, 7))
    pygame.draw.rect(sm, pc, (0, 1, 16, 5))
    pygame.draw.line(sm, tuple(min(255, c + 50) for c in pc), (0, 1), (15, 1))
    pygame.draw.line(sm, tuple(max(0, c - 50) for c in pc), (0, 5), (15, 5))
    _px(sm, 4, 3, OUT)
    _px(sm, 12, 3, OUT)
    T["semi"] = sm
    # ---- pillar (2 tiles wide): tree stump / sandstone / ice / basalt
    pm = [(130, 84, 52), (220, 176, 110), (150, 200, 240), (90, 60, 72)][theme]
    pd = tuple(max(0, c - 50) for c in pm)
    pl = tuple(min(255, c + 50) for c in pm)
    for side in ("l", "r"):
        for top_ in (False, True):
            p = pygame.Surface((TILE, TILE))
            p.fill(pm)
            if side == "l":
                pygame.draw.rect(p, OUT, (0, 0, 1, 16))
                pygame.draw.rect(p, pl, (2, 0, 3, 16))
                pygame.draw.rect(p, pd, (9, 0, 2, 16))
            else:
                pygame.draw.rect(p, OUT, (15, 0, 1, 16))
                pygame.draw.rect(p, pd, (10, 0, 4, 16))
                pygame.draw.rect(p, pl, (2, 0, 1, 16))
            if top_:
                ring = [(232, 190, 120), (250, 220, 160), (230, 250, 255), (255, 130, 50)][theme]
                pygame.draw.rect(p, OUT, (0, 0, 16, 6))
                pygame.draw.rect(p, ring, (0 if side == "l" else 0, 1, 16, 4))
                pygame.draw.line(p, pd, (0, 3), (15, 3))
                if side == "l":
                    pygame.draw.rect(p, OUT, (0, 0, 1, 16))
                else:
                    pygame.draw.rect(p, OUT, (15, 0, 1, 16))
            T["pil_%s%s" % (side, "t" if top_ else "")] = p
    # ---- spikes
    sp = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    for i in range(4):
        x = i * 4
        pygame.draw.polygon(sp, OUT, [(x, 16), (x + 2, 5), (x + 4, 16)])
        pygame.draw.polygon(sp, (200, 206, 220), [(x + 1, 15), (x + 2, 7), (x + 3, 15)])
        _px(sp, x + 2, 8, (255, 255, 255))
    T["spike"] = sp
    # ---- liquid (lava or water), 4 frames
    for f in range(4):
        lv = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
        if theme == 3 or castle:
            c1, c2, c3 = (255, 120, 30), (220, 60, 20), (255, 220, 90)
        elif theme == 2:
            c1, c2, c3 = (90, 150, 220), (60, 110, 190), (220, 240, 255)
        else:
            c1, c2, c3 = (60, 140, 230), (40, 100, 200), (200, 230, 255)
        lv.fill(c2)
        for x in range(16):
            y = int(2 + math.sin((x + f * 4) * 0.4) * 1.5)
            pygame.draw.line(lv, c1, (x, y), (x, 8))
            _px(lv, x, y, c3)
        T["liq%d" % f] = lv
    T["liqfill"] = pygame.Surface((TILE, TILE))
    T["liqfill"].fill(c2)
    # ---- bridge (boss rooms)
    bg = pygame.Surface((TILE, TILE), pygame.SRCALPHA)
    pygame.draw.rect(bg, OUT, (0, 0, 16, 7))
    pygame.draw.rect(bg, (150, 100, 60), (1, 1, 14, 5))
    pygame.draw.line(bg, (200, 150, 100), (1, 1), (14, 1))
    pygame.draw.line(bg, OUT, (8, 0), (8, 6))
    T["bridge"] = bg
    return T


# --------------------------------------------------------------- backgrounds

def _grad(s, y0, y1, c0, c1, steps=8):
    h = y1 - y0
    for y in range(y0, y1):
        f = (y - y0) / max(1, h) * steps
        lv = int(f)
        frac = f - lv
        a = [int(c0[i] + (c1[i] - c0[i]) * lv / steps) for i in range(3)]
        b = [int(c0[i] + (c1[i] - c0[i]) * min(steps, lv + 1) / steps) for i in range(3)]
        for x in range(s.get_width()):
            s.set_at((x, y), b if frac * 16 > BAYER[y % 4][x % 4] else a)


def _hills(s, base, amp, col, seed, step=8, smooth=True, peaks=False):
    rnd = random.Random(seed)
    w = s.get_width()
    pts = [(0, H)]
    ph = rnd.uniform(0, 6)
    for x in range(0, w + step, step):
        if peaks:
            y = base - abs(math.sin(x * 0.012 + ph)) * amp * 3 - rnd.uniform(0, amp * 0.5)
        else:
            y = base - (math.sin(x * 0.02 + ph) * 0.5 + 0.5) * amp - math.sin(x * 0.05 + ph * 2) * amp * 0.25
        pts.append((x, int(y)))
    pts.append((w, H))
    pygame.draw.polygon(s, col, pts)
    # highlight edge
    lt = tuple(min(255, c + 24) for c in col)
    pygame.draw.lines(s, lt, False, pts[1:-1], 1)


class Background:
    def __init__(self, theme, castle=False):
        self.theme = theme
        self.castle = castle
        self.layers = []  # (surface, parallax factor, y)
        W2 = W * 2
        if castle:
            far = pygame.Surface((W2, H))
            _grad(far, 0, H, (30, 24, 40), (60, 40, 60))
            for x in range(0, W2, 64):
                for y in range(16, H, 48):
                    pygame.draw.rect(far, (24, 18, 32), (x + 20, y, 20, 30), border_radius=8)
                    pygame.draw.rect(far, (90, 70, 110), (x + 22, y + 2, 16, 26), border_radius=7)
            for y in range(0, H, 12):
                pygame.draw.line(far, (46, 36, 56), (0, y), (W2, y))
            self.layers.append((far, 0.3, 0))
            return
        th = THEMES[theme]
        sky = pygame.Surface((W, H))
        _grad(sky, 0, H, th["sky"][0], th["sky"][1])
        self.sky = sky
        rnd = random.Random(theme)
        if theme == 0:
            l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
            _hills(l1, 150, 40, (120, 200, 150), 1, peaks=False)
            l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
            _hills(l2, 180, 30, (70, 170, 90), 2)
            for i in range(10):
                x, y = rnd.randrange(W2), rnd.randrange(150, 190)
                pygame.draw.circle(l2, (40, 130, 70), (x, y), 10)
                pygame.draw.circle(l2, (90, 190, 100), (x - 2, y - 3), 5)
            self.layers += [(self.clouds((255, 255, 255)), 0.1, 0), (l1, 0.25, 0), (l2, 0.5, 0)]
        elif theme == 1:
            l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
            for i in range(4):
                x = 80 + i * 190
                pygame.draw.polygon(l1, (220, 150, 90), [(x - 50, 160), (x, 100), (x + 50, 160)])
                pygame.draw.polygon(l1, (190, 120, 70), [(x, 100), (x + 50, 160), (x + 10, 160)])
            l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
            _hills(l2, 175, 25, (236, 180, 110), 5)
            for i in range(8):
                x = rnd.randrange(W2)
                y = 170
                pygame.draw.rect(l2, (70, 140, 70), (x, y - 20, 4, 20))
                pygame.draw.rect(l2, (70, 140, 70), (x - 5, y - 14, 4, 3))
                pygame.draw.rect(l2, (70, 140, 70), (x - 5, y - 18, 2, 6))
                pygame.draw.rect(l2, (70, 140, 70), (x + 5, y - 12, 4, 3))
                pygame.draw.rect(l2, (70, 140, 70), (x + 7, y - 16, 2, 6))
            sun = pygame.Surface((W2, H), pygame.SRCALPHA)
            pygame.draw.circle(sun, (255, 240, 190), (300, 50), 26)
            self.layers += [(sun, 0.02, 0), (l1, 0.2, 0), (l2, 0.45, 0)]
        elif theme == 2:
            l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
            _hills(l1, 150, 30, (180, 200, 236), 7, peaks=True)
            for x in range(0, W2, 6):
                pass
            l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
            _hills(l2, 185, 30, (220, 234, 250), 8)
            for i in range(9):
                x = rnd.randrange(W2)
                pygame.draw.polygon(l2, (60, 110, 110), [(x, 150), (x - 9, 182), (x + 9, 182)])
                pygame.draw.polygon(l2, (240, 248, 255), [(x, 150), (x - 4, 162), (x + 4, 162)])
            self.layers += [(self.clouds((240, 246, 255)), 0.1, 0), (l1, 0.2, 0), (l2, 0.45, 0)]
        else:
            l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
            for i in range(3):
                x = 120 + i * 260
                pygame.draw.polygon(l1, (60, 26, 34), [(x - 90, 190), (x - 18, 70), (x + 18, 70), (x + 90, 190)])
                pygame.draw.rect(l1, (255, 120, 40), (x - 16, 70, 32, 4))
                pygame.draw.line(l1, (255, 90, 30), (x - 4, 74), (x - 20, 140), 2)
            l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
            _hills(l2, 190, 25, (44, 20, 30), 13, peaks=True)
            self.layers += [(l1, 0.2, 0), (l2, 0.45, 0)]

    def clouds(self, col):
        s = pygame.Surface((W * 2, H), pygame.SRCALPHA)
        rnd = random.Random(self.theme + 40)
        for i in range(7):
            x, y = rnd.randrange(W * 2), rnd.randrange(10, 80)
            sh = tuple(max(0, c - 30) for c in col)
            for dx, r in ((0, 10), (12, 13), (26, 10)):
                pygame.draw.circle(s, sh, (x + dx, y + 2), r)
            for dx, r in ((0, 9), (12, 12), (26, 9)):
                pygame.draw.circle(s, col, (x + dx, y), r)
        return s

    def draw(self, s, cam_x, cam_y, t):
        if self.castle:
            pass
        else:
            s.blit(self.sky, (0, 0))
        for surf, f, y in self.layers:
            w = surf.get_width()
            ox = -int(cam_x * f) % w
            s.blit(surf, (ox - w, y - int(cam_y * f * 0.5)))
            s.blit(surf, (ox, y - int(cam_y * f * 0.5)))
        if self.theme == 2 and not self.castle:
            for i in range(40):
                x = (i * 97 + t * (0.4 + (i % 3) * 0.2) - cam_x * 0.6) % W
                y = (i * 53 + t * (0.6 + (i % 4) * 0.15)) % H
                s.set_at((int(x), int(y)), (255, 255, 255))
        if self.theme == 3 or self.castle:
            for i in range(14):
                x = (i * 71 - cam_x * 0.5) % W
                y = H - ((i * 37 + t * (0.5 + (i % 3) * 0.3)) % H)
                s.set_at((int(x), int(y)), (255, 160, 60))
