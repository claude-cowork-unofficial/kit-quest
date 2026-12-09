"""High-resolution (2x, 32-bit style) art for Woof Quest.

Sprites are designed on a 16 px grid in linux/kq/sprites.py and upscaled here with EPX smoothing,
selective outlines and rim lighting. Tiles, backgrounds and fonts are drawn natively at 2x.
Game logic still works in 16 px tiles; only the pictures have twice the detail."""
import math, random
import numpy as np
import pygame

S = 2                       # detail factor
T = 16 * S                  # tile size in pixels
W, H = 384 * S, 216 * S     # screen size in pixels
OUT = (36, 22, 34)


# ------------------------------------------------------------------ helpers
def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def lighten(c, t):
    return mix(c, (255, 255, 255), t)


def darken(c, t):
    return mix(c, (14, 8, 20), t)


def to_arr(surf):
    a = np.zeros((surf.get_height(), surf.get_width(), 4), np.int32)
    a[..., :3] = pygame.surfarray.array3d(surf).transpose(1, 0, 2)
    a[..., 3] = pygame.surfarray.array_alpha(surf).T
    return a


def to_surf(a):
    h, w = a.shape[:2]
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.surfarray.blit_array(s, np.ascontiguousarray(a[..., :3].transpose(1, 0, 2)).astype(np.uint8))
    al = pygame.surfarray.pixels_alpha(s)
    al[...] = a[..., 3].T.astype(np.uint8)
    del al
    return s


# ------------------------------------------------------------------ sprite upscaler
def epx(a):
    """EPX / Scale2x: doubles size and rounds off diagonal steps."""
    h, w = a.shape[:2]
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), mode="edge")
    P = p[1:-1, 1:-1]
    A_, B_, C_, D_ = p[:-2, 1:-1], p[1:-1, 2:], p[1:-1, :-2], p[2:, 1:-1]   # up, right, left, down
    eq = lambda x, y: np.all(x == y, axis=2)
    o = np.zeros((h * 2, w * 2, 4), np.int32)
    c1 = np.where((eq(C_, A_) & ~eq(C_, D_) & ~eq(A_, B_))[..., None], A_, P)
    c2 = np.where((eq(A_, B_) & ~eq(A_, C_) & ~eq(B_, D_))[..., None], B_, P)
    c3 = np.where((eq(D_, C_) & ~eq(D_, B_) & ~eq(C_, A_))[..., None], C_, P)
    c4 = np.where((eq(B_, D_) & ~eq(B_, A_) & ~eq(D_, C_))[..., None], D_, P)
    o[0::2, 0::2], o[0::2, 1::2], o[1::2, 0::2], o[1::2, 1::2] = c1, c2, c3, c4
    return o


def shift(m, dy, dx, fill):
    h, w = m.shape[:2]
    o = np.full_like(m, fill)
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    o[yd, xd] = m[ys, xs]
    return o


def hd_sprite(surf, outline=OUT):
    a = epx(to_arr(surf))
    rgb = a[..., :3].astype(np.float64)
    opaque = a[..., 3] > 0
    is_out = opaque & (np.abs(a[..., :3] - np.array(outline)).sum(axis=2) < 30)
    color = opaque & ~is_out
    # selective outline: the inner half of each outline takes a dark shade of the color it borders
    near = np.zeros(a.shape[:2], bool)
    acc = np.zeros(a.shape[:2] + (3,))
    cnt = np.zeros(a.shape[:2])
    touches_clear = np.zeros(a.shape[:2], bool)
    for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        c = shift(color, dy, dx, False)
        acc += np.where(c[..., None], shift(rgb, dy, dx, 0), 0)
        cnt += c
        touches_clear |= ~shift(opaque, dy, dx, False)
    inner = is_out & (cnt > 0) & ~touches_clear
    avg = acc / np.maximum(cnt, 1)[..., None]
    rgb = np.where(inner[..., None], avg * 0.55 + np.array(outline) * 0.45, rgb)
    # rim lighting: lit from the top-left
    solid = color | inner
    lit = color & ~shift(solid, 1, 0, False)                         # top edge of a shape
    lit |= color & ~shift(solid, 0, 1, False) & ~shift(solid, 1, 1, False)
    shade = color & (~shift(solid, -2, 0, False) | ~shift(solid, 0, -2, False))
    rgb = np.where((lit & ~shade)[..., None], rgb + (255 - rgb) * 0.28, rgb)
    rgb = np.where((shade & ~lit)[..., None], rgb * 0.78, rgb)
    a[..., :3] = np.clip(rgb, 0, 255).astype(np.int32)
    return to_surf(a)


# ------------------------------------------------------------------ tiles (native 32 px)
def noise_fill(s, base, var, rnd, rect=None):
    x0, y0, w, h = rect or (0, 0, s.get_width(), s.get_height())
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            d = rnd.randint(-var, var)
            s.set_at((x, y), tuple(max(0, min(255, c + d)) for c in base))


def bevel(s, r, light, dark, w=2):
    x, y, ww, hh = r
    pygame.draw.rect(s, light, (x, y, ww, w))
    pygame.draw.rect(s, light, (x, y, w, hh))
    pygame.draw.rect(s, dark, (x, y + hh - w, ww, w))
    pygame.draw.rect(s, dark, (x + ww - w, y, w, hh))


def make_tiles(theme, castle, THEMES, CASTLE):
    th = THEMES[theme]
    rnd = random.Random(theme * 11 + castle)
    R = {}
    fm, fd, fl = (CASTLE if castle else th)["fill"]
    # ---- ground fill
    fill = pygame.Surface((T, T))
    if castle:
        fill.fill(fm)
        for (bx, by, bw, bh) in ((0, 0, 32, 16), (-16, 16, 32, 16), (16, 16, 32, 16)):
            noise_fill(fill, fm, 6, rnd, (max(0, bx), by, min(bw, 32 - max(0, bx)), bh))
            pygame.draw.rect(fill, fd, (bx, by + bh - 2, bw, 2))
            pygame.draw.rect(fill, fl, (bx, by, bw, 1))
            pygame.draw.rect(fill, fd, (bx + bw - 1, by, 1, bh))
            pygame.draw.rect(fill, fl, (bx, by, 1, bh))
    else:
        noise_fill(fill, fm, 7, rnd)
        for i in range(7):
            x, y, r = rnd.randrange(3, 29), rnd.randrange(3, 29), rnd.choice((2, 2, 3))
            pygame.draw.ellipse(fill, fd, (x - r, y - r + 1, r * 2 + 1, r * 2))
            pygame.draw.ellipse(fill, mix(fm, fl, 0.6), (x - r, y - r, r * 2, r * 2 - 1))
            fill.set_at((x - 1, y - r + 1), lighten(fl, 0.3))
        for i in range(14):
            fill.set_at((rnd.randrange(32), rnd.randrange(32)), fd)
    R["fill"] = fill
    # ---- ground top
    top = fill.copy()
    if castle:
        pygame.draw.rect(top, fl, (0, 0, 32, 3))
        pygame.draw.rect(top, lighten(fl, 0.3), (0, 0, 32, 1))
    else:
        tl, tm, td = th["top"]
        for x in range(32):
            h = 10 + int(2.5 * math.sin(x * 0.9) + 1.5 * math.sin(x * 2.3 + 1))
            for y in range(h):
                t = y / h
                c = mix(tl, tm, min(1, t * 2.2)) if t < 0.6 else mix(tm, td, (t - 0.6) / 0.4)
                top.set_at((x, y), c)
            top.set_at((x, h), darken(td, 0.25))
            if x % 4 == 1:
                top.set_at((x, 0), lighten(tl, 0.5))
                top.set_at((x, 1), lighten(tl, 0.25))
        if theme == 0:
            for (fx, fc) in ((7, (255, 240, 120)), (23, (255, 140, 170))):
                pygame.draw.circle(top, fc, (fx, 4), 2)
                top.set_at((fx, 4), (255, 255, 255))
        if theme == 3:
            for x in (6, 22):
                pygame.draw.line(top, (255, 140, 40), (x, 11), (x + 2, 15), 2)
                top.set_at((x + 1, 13), (255, 230, 120))
    R["top"] = top
    # ---- brick
    bm, bd, bl = th["brick"] if not castle else CASTLE["fill"]
    br = pygame.Surface((T, T))
    br.fill(darken(bd, 0.35))
    for row in range(4):
        y = row * 8
        off = 0 if row % 2 == 0 else 16
        for bx in (off - 16, off, off + 16):
            r = pygame.Rect(bx + 1, y + 1, 15, 7).clip(pygame.Rect(0, 0, 32, 32))
            if r.w <= 0:
                continue
            noise_fill(br, bm, 5, rnd, r)
            pygame.draw.line(br, lighten(bl, 0.2), (r.x, r.y), (r.right - 1, r.y))
            pygame.draw.line(br, bd, (r.x, r.bottom - 1), (r.right - 1, r.bottom - 1))
    pygame.draw.rect(br, OUT, (0, 0, 32, 32), 1)
    R["brick"] = br
    # ---- lucky block (gold, star emblem), 4 shine frames
    gold, goldl, goldd = (236, 168, 40), (255, 226, 120), (170, 98, 20)
    star = [(16, 6), (19, 12), (26, 13), (21, 18), (23, 25), (16, 21), (9, 25), (11, 18), (6, 13), (13, 12)]
    for f in range(4):
        lk = pygame.Surface((T, T))
        for y in range(32):
            pygame.draw.line(lk, mix(goldl, gold, min(1, y / 14)) if y < 16 else mix(gold, goldd, (y - 16) / 20), (0, y), (31, y))
        bevel(lk, (1, 1, 30, 30), lighten(goldl, 0.3), goldd, 2)
        for (x, y) in ((4, 4), (27, 4), (4, 27), (27, 27)):
            pygame.draw.circle(lk, goldd, (x, y), 2)
            lk.set_at((x - 1, y - 1), lighten(goldl, 0.5))
        pygame.draw.polygon(lk, (140, 76, 18), [(x + 1, y + 2) for x, y in star])
        col = [(255, 255, 255), (255, 248, 200), (255, 236, 150), (255, 248, 200)][f]
        pygame.draw.polygon(lk, col, star)
        pygame.draw.polygon(lk, lighten(col, 0.5), star[:4] + [(16, 15)])
        gx = [8, 14, 20, 26][f]
        pygame.draw.line(lk, (255, 255, 255), (gx - 4, 3), (gx - 7, 8), 2)
        pygame.draw.rect(lk, OUT, (0, 0, 32, 32), 1)
        R["lucky%d" % f] = lk
    used = pygame.Surface((T, T))
    noise_fill(used, (150, 100, 64), 5, rnd)
    bevel(used, (1, 1, 30, 30), (196, 146, 100), (104, 66, 40), 2)
    for (x, y) in ((6, 6), (25, 6), (6, 25), (25, 25)):
        pygame.draw.circle(used, (90, 56, 34), (x, y), 2)
    pygame.draw.rect(used, OUT, (0, 0, 32, 32), 1)
    R["used"] = used
    # ---- hard block (beveled stone)
    base = (170, 160, 150) if theme != 2 else (170, 200, 230)
    if theme == 3 or castle:
        base = (130, 120, 140)
    hd = pygame.Surface((T, T))
    noise_fill(hd, base, 5, rnd)
    pygame.draw.polygon(hd, lighten(base, 0.35), [(0, 0), (31, 0), (25, 6), (6, 6), (6, 25), (0, 31)])
    pygame.draw.polygon(hd, darken(base, 0.35), [(31, 31), (0, 31), (6, 25), (25, 25), (25, 6), (31, 0)])
    pygame.draw.line(hd, lighten(base, 0.6), (1, 1), (29, 1))
    pygame.draw.rect(hd, lighten(base, 0.12), (7, 7, 18, 18))
    noise_fill(hd, lighten(base, 0.12), 4, rnd, (7, 7, 18, 18))
    pygame.draw.rect(hd, OUT, (0, 0, 32, 32), 1)
    R["hard"] = hd
    # ---- semi-solid ledge (top 14 px)
    sm = pygame.Surface((T, T), pygame.SRCALPHA)
    pc = [(180, 120, 70), (200, 150, 90), (160, 210, 250), (110, 80, 90)][theme]
    pygame.draw.rect(sm, OUT, (0, 0, 32, 14))
    for y in range(2, 12):
        pygame.draw.line(sm, mix(lighten(pc, 0.3), darken(pc, 0.25), (y - 2) / 9), (0, y), (31, y))
    pygame.draw.line(sm, lighten(pc, 0.55), (0, 2), (31, 2))
    for gx in (5, 13, 22, 28):
        pygame.draw.line(sm, darken(pc, 0.15), (gx, 5), (gx + 4, 5))
    for nx in (8, 24):
        pygame.draw.circle(sm, darken(pc, 0.5), (nx, 7), 2)
        sm.set_at((nx - 1, 6), lighten(pc, 0.6))
    R["semi"] = sm
    # ---- pillar halves (cylinder shading across 64 px)
    pm = [(130, 84, 52), (220, 176, 110), (150, 200, 240), (90, 60, 72)][theme]
    ring = [(232, 190, 120), (250, 220, 160), (230, 250, 255), (255, 130, 50)][theme]
    for side in ("l", "r"):
        for top_ in (False, True):
            p = pygame.Surface((T, T))
            for x in range(32):
                gx = x if side == "l" else x + 32
                t = gx / 63
                c = lighten(pm, 0.35 * (1 - t / 0.35)) if t < 0.35 else darken(pm, 0.45 * (t - 0.35) / 0.65)
                pygame.draw.line(p, c, (x, 0), (x, 31))
            for i in range(6):
                x = rnd.randrange(2, 30)
                y = rnd.randrange(0, 28)
                pygame.draw.line(p, darken(pm, 0.2), (x, y), (x, y + 4))
            if top_:
                pygame.draw.rect(p, OUT, (0, 0, 32, 12))
                for y in range(2, 10):
                    pygame.draw.line(p, mix(lighten(ring, 0.2), darken(ring, 0.15), (y - 2) / 7), (0, y), (31, y))
                cx = 32 if side == "l" else 0
                for rr in (8, 16, 24):
                    pygame.draw.ellipse(p, darken(ring, 0.2), (cx - rr, 6 - rr // 6, rr * 2, rr // 3), 1)
            if side == "l":
                pygame.draw.rect(p, OUT, (0, 0, 2, 32))
            else:
                pygame.draw.rect(p, OUT, (30, 0, 2, 32))
            R["pil_%s%s" % (side, "t" if top_ else "")] = p
    # ---- spikes
    sp = pygame.Surface((T, T), pygame.SRCALPHA)
    for i in range(4):
        x = i * 8
        pygame.draw.polygon(sp, OUT, [(x, 32), (x + 4, 9), (x + 8, 32)])
        pygame.draw.polygon(sp, (176, 182, 200), [(x + 1, 31), (x + 4, 13), (x + 7, 31)])
        pygame.draw.polygon(sp, (236, 240, 250), [(x + 2, 31), (x + 4, 13), (x + 4, 31)])
        sp.set_at((x + 4, 14), (255, 255, 255))
    R["spike"] = sp
    # ---- liquid, 4 frames
    if theme == 3 or castle:
        c1, c2, c3 = (255, 120, 30), (210, 54, 20), (255, 226, 100)
    elif theme == 2:
        c1, c2, c3 = (90, 150, 220), (54, 100, 180), (226, 244, 255)
    else:
        c1, c2, c3 = (60, 140, 230), (36, 92, 190), (206, 234, 255)
    for f in range(4):
        lv = pygame.Surface((T, T), pygame.SRCALPHA)
        for x in range(32):
            y = int(4 + math.sin((x + f * 8) * 0.2) * 3)
            for yy in range(y, 32):
                lv.set_at((x, yy), mix(c1, c2, min(1, (yy - y) / 22)))
            lv.set_at((x, y), c3)
            if (x + f * 3) % 11 == 0:
                lv.set_at((x, y + 1), c3)
        R["liq%d" % f] = lv
    lf = pygame.Surface((T, T))
    for y in range(32):
        pygame.draw.line(lf, mix(c2, darken(c2, 0.3), y / 31), (0, y), (31, y))
    for i in range(3):
        lf.set_at((rnd.randrange(32), rnd.randrange(32)), c1)
    R["liqfill"] = lf
    # ---- bridge (boss rooms)
    bgt = pygame.Surface((T, T), pygame.SRCALPHA)
    pygame.draw.rect(bgt, OUT, (0, 0, 32, 14))
    for y in range(2, 12):
        pygame.draw.line(bgt, mix((206, 156, 104), (130, 84, 50), (y - 2) / 9), (1, y), (30, y))
    pygame.draw.line(bgt, OUT, (16, 0), (16, 13), 2)
    for nx in (6, 26):
        pygame.draw.circle(bgt, (90, 60, 40), (nx, 7), 2)
    R["bridge"] = bgt
    return R


# ------------------------------------------------------------------ backgrounds (native 2x)
def grad(surf, c0, c1, y0=0, y1=None):
    y1 = surf.get_height() if y1 is None else y1
    for y in range(y0, y1):
        pygame.draw.line(surf, mix(c0, c1, (y - y0) / max(1, y1 - y0 - 1)), (0, y), (surf.get_width() - 1, y))


def hills(surf, base, amp, col, seed, peaks=False, shade=0.25):
    rnd = random.Random(seed)
    w, h = surf.get_size()
    ph = rnd.uniform(0, 6)
    hl = lighten(col, 0.22)
    for x in range(w):
        gx = x / S
        if peaks:
            y = base - abs(math.sin(gx * 0.012 + ph)) * amp * 3 - (math.sin(gx * 0.31 + ph) * 0.5 + 0.5) * amp * 0.25
        else:
            y = base - (math.sin(gx * 0.02 + ph) * 0.5 + 0.5) * amp - math.sin(gx * 0.05 + ph * 2) * amp * 0.25
        y = int(y * S)
        for yy in range(y, h):
            t = min(1, (yy - y) / (70 * S))
            surf.set_at((x, yy), (*mix(col, darken(col, shade), t), 255))
        surf.set_at((x, y), (*hl, 255))
        surf.set_at((x, y + 1), (*mix(hl, col, 0.5), 255))
        if peaks and y < (base - amp * 1.6) * S:
            for yy in range(y, min(h, y + 10)):
                surf.set_at((x, yy), (*lighten(col, 0.6), 255))


def tree(s, x, y, r, dark, light):
    pygame.draw.circle(s, darken(dark, 0.25), (x + 2, y + 3), r)
    pygame.draw.circle(s, dark, (x, y), r)
    pygame.draw.circle(s, light, (x - r // 4, y - r // 4), int(r * 0.6))
    pygame.draw.circle(s, lighten(light, 0.25), (x - r // 3, y - r // 3), max(2, r // 4))


def clouds(theme, col):
    s = pygame.Surface((W * 2, H), pygame.SRCALPHA)
    rnd = random.Random(theme + 40)
    sh = mix(col, (150, 170, 210), 0.35)
    for i in range(7):
        x, y = rnd.randrange(W * 2), rnd.randrange(10, 80) * S
        parts = [(0, 10), (12, 13), (26, 10), (7, 8), (19, 9)]
        for dx, r in parts:
            pygame.draw.circle(s, sh, (x + dx * S, y + 3 * S), r * S)
        for dx, r in parts:
            pygame.draw.circle(s, col, (x + dx * S, y), r * S - 1)
        for dx, r in parts[:3]:
            pygame.draw.circle(s, lighten(col, 0.6), (x + dx * S - 4, y - r), r * S // 3)
    return s


def backgrounds(theme, castle, THEMES):
    """Returns (sky or None, [layer surfaces]) with the same layer order as the game expects."""
    W2 = W * 2
    if castle:
        far = pygame.Surface((W2, H))
        grad(far, (24, 18, 36), (66, 44, 66))
        for x in range(0, W2, 64 * S):
            for y in range(16 * S, H, 48 * S):
                pygame.draw.rect(far, (20, 14, 28), (x + 20 * S, y, 20 * S, 30 * S), border_radius=16)
                for yy in range(26 * S):
                    pygame.draw.line(far, mix((120, 96, 150), (60, 46, 86), yy / (26 * S)), (x + 22 * S, y + 2 * S + yy), (x + 37 * S, y + 2 * S + yy))
                pygame.draw.rect(far, (20, 14, 28), (x + 29 * S, y + 2 * S, 2, 26 * S))
            pygame.draw.rect(far, (255, 150, 60), (x + 6 * S, 120 * S, 3 * S, 8 * S))
            pygame.draw.circle(far, (255, 220, 120), (x + 7 * S + 1, 118 * S), 4)
        for y in range(0, H, 12 * S):
            pygame.draw.line(far, (48, 36, 58), (0, y), (W2, y), 2)
        return None, [far]
    th = THEMES[theme]
    sky = pygame.Surface((W, H))
    grad(sky, th["sky"][0], th["sky"][1])
    rnd = random.Random(theme)
    if theme == 0:
        l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
        hills(l1, 150, 40, (120, 200, 150), 1)
        l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
        hills(l2, 180, 30, (70, 170, 90), 2)
        for i in range(14):
            x, y = rnd.randrange(W2), rnd.randrange(150, 190) * S
            tree(l2, x, y, rnd.choice((16, 20, 24)), (40, 130, 70), (90, 190, 100))
        return sky, [clouds(theme, (255, 255, 255)), l1, l2]
    if theme == 1:
        sun = pygame.Surface((W2, H), pygame.SRCALPHA)
        for r in range(60, 26, -4):
            pygame.draw.circle(sun, (255, 236, 180, int(40 * (60 - r) / 34)), (300 * S, 50 * S), r * S)
        pygame.draw.circle(sun, (255, 244, 200), (300 * S, 50 * S), 26 * S)
        l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
        for i in range(4):
            x = (80 + i * 190) * S
            pygame.draw.polygon(l1, (226, 156, 96), [(x - 50 * S, 160 * S), (x, 100 * S), (x + 50 * S, 160 * S)])
            pygame.draw.polygon(l1, (186, 116, 68), [(x, 100 * S), (x + 50 * S, 160 * S), (x + 10 * S, 160 * S)])
            for k in range(1, 6):
                yy = (100 + k * 10) * S
                pygame.draw.line(l1, (200, 132, 80), (x - k * 8 * S, yy), (x + int(k * 1.6 * S), yy), 1)
        l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
        hills(l2, 175, 25, (236, 180, 110), 5, shade=0.2)
        for i in range(10):
            x, y = rnd.randrange(W2), 172 * S
            g, gl = (60, 130, 66), (96, 170, 90)
            pygame.draw.rect(l2, g, (x, y - 40, 9, 40), border_radius=4)
            pygame.draw.rect(l2, gl, (x + 2, y - 38, 3, 36), border_radius=2)
            pygame.draw.rect(l2, g, (x - 11, y - 26, 11, 6), border_radius=3)
            pygame.draw.rect(l2, g, (x - 11, y - 36, 5, 14), border_radius=3)
            pygame.draw.rect(l2, g, (x + 9, y - 22, 10, 6), border_radius=3)
            pygame.draw.rect(l2, g, (x + 14, y - 32, 5, 14), border_radius=3)
        return sky, [sun, l1, l2]
    if theme == 2:
        l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
        hills(l1, 150, 30, (176, 196, 234), 7, peaks=True)
        l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
        hills(l2, 185, 30, (220, 234, 250), 8, shade=0.15)
        for i in range(12):
            x = rnd.randrange(W2)
            b = (rnd.randrange(150, 170)) * S
            for k, (w_, t_) in enumerate(((10, 0), (14, 10), (18, 20))):
                pygame.draw.polygon(l2, (50, 100, 104), [(x, b + t_ * S - 4), (x - w_ * S, b + (t_ + 14) * S), (x + w_ * S, b + (t_ + 14) * S)])
                pygame.draw.polygon(l2, (240, 248, 255), [(x, b + t_ * S - 4), (x - w_ * S // 2, b + (t_ + 6) * S), (x + w_ * S // 2, b + (t_ + 6) * S)])
            pygame.draw.rect(l2, (90, 60, 40), (x - 3, b + 34 * S, 6, 6 * S))
        return sky, [clouds(theme, (240, 246, 255)), l1, l2]
    l1 = pygame.Surface((W2, H), pygame.SRCALPHA)
    for i in range(3):
        x = (120 + i * 260) * S
        pygame.draw.polygon(l1, (64, 28, 36), [(x - 90 * S, 190 * S), (x - 18 * S, 70 * S), (x + 18 * S, 70 * S), (x + 90 * S, 190 * S)])
        pygame.draw.polygon(l1, (44, 18, 28), [(x + 4 * S, 70 * S), (x + 18 * S, 70 * S), (x + 90 * S, 190 * S), (x + 30 * S, 190 * S)])
        for r in range(40, 0, -5):
            pygame.draw.circle(l1, (255, 120, 40, 6), (x, 66 * S), r * S)
        pygame.draw.rect(l1, (255, 130, 40), (x - 16 * S, 70 * S, 32 * S, 4 * S))
        pygame.draw.rect(l1, (255, 220, 110), (x - 12 * S, 70 * S, 24 * S, 2))
        pygame.draw.line(l1, (255, 96, 30), (x - 4 * S, 74 * S), (x - 20 * S, 140 * S), 4)
        pygame.draw.line(l1, (255, 180, 60), (x - 4 * S, 74 * S), (x - 20 * S, 140 * S), 1)
    l2 = pygame.Surface((W2, H), pygame.SRCALPHA)
    hills(l2, 190, 25, (48, 22, 32), 13, peaks=True, shade=0.4)
    return sky, [l1, l2]


# ------------------------------------------------------------------ fonts (2x, antialiased)
def font_sheet(size):
    f = pygame.font.Font(None, size * S)
    imgs = [f.render(chr(c), True, (255, 255, 255)) for c in range(32, 127)]
    widths = [i.get_width() for i in imgs]
    h = max(i.get_height() for i in imgs)
    sheet = pygame.Surface((sum(widths), h), pygame.SRCALPHA)
    x = 0
    for img in imgs:
        sheet.blit(img, (x, 0))
        x += img.get_width()
    return sheet, widths, h
