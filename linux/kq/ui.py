"""Text and panel helpers in a chunky pixel style."""
import pygame

OUTLINE = (24, 16, 32)

_fonts = {}


def font(size):
    size = max(size, 11)
    f = _fonts.get(size)
    if f is None:
        f = pygame.font.Font(None, size)
        _fonts[size] = f
    return f


def text(s, msg, x, y, size=12, color=(255, 255, 255), align="left", outline=True, shadow_col=OUTLINE):
    f = font(size)
    img = f.render(str(msg), False, color)
    w, h = img.get_size()
    if align == "center":
        x -= w // 2
    elif align == "right":
        x -= w
    if outline:
        o = f.render(str(msg), False, shadow_col)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1)):
            s.blit(o, (x + dx, y + dy))
    s.blit(img, (x, y))
    return w, h


def text_size(msg, size=12):
    return font(size).size(str(msg))


def panel(s, rect, fill=(30, 26, 48), border=(240, 240, 250), border2=OUTLINE):
    r = pygame.Rect(rect)
    pygame.draw.rect(s, border2, r.inflate(2, 2))
    pygame.draw.rect(s, border, r)
    pygame.draw.rect(s, fill, r.inflate(-2, -2))


def big_text(s, msg, x, y, size=40, color=(255, 230, 80), outline_col=OUTLINE, thick=2):
    f = font(size)
    img = f.render(msg, False, color)
    o = f.render(msg, False, outline_col)
    w, h = img.get_size()
    x -= w // 2
    y -= h // 2
    for dx in range(-thick, thick + 1):
        for dy in range(-thick, thick + 1):
            if dx or dy:
                s.blit(o, (x + dx, y + dy))
    s.blit(img, (x, y))
